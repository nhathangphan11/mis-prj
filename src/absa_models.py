"""Mô hình phân tích cảm xúc theo khía cạnh (ABSA) – thang 5 mức – so sánh 4 mô hình.

  - bilstm         : nhúng từ học từ đầu (từ đã tách bằng pyvi) -> BiLSTM 2 lớp -> pooling trung bình
                     -> 1 bộ phân loại / khía cạnh. Không dùng mô hình tiền huấn luyện.
  - phobert_bilstm : giống trên nhưng đầu vào là nhúng ngữ cảnh của PhoBERT (đóng băng) thay cho nhúng từ.
  - phobert_ft     : tinh chỉnh toàn bộ PhoBERT, đầu vào cặp câu "khía cạnh </s> vế", phân loại 5 mức
                     từ token <s>.
  - phobert_ft_bilstm : như phobert_ft nhưng thay đầu phân loại bằng BiLSTM 2 lớp chạy trên toàn bộ token
                     của PhoBERT (cùng được tinh chỉnh) -> pooling trung bình -> phân loại 5 mức.

Đơn vị là VẾ (mệnh đề); nhãn theo cặp (vế, khía cạnh), 8 khía cạnh. Hai mô hình BiLSTM dùng chung kiến trúc,
siêu tham số và cách huấn luyện, chỉ khác lớp nhúng – nên hiệu số giữa chúng là đóng góp của PhoBERT.

Chạy:  python src/absa_models.py --eval-set dev --seeds 5 --ft-seeds 3
Chỉ chạy thêm 1 mô hình và giữ kết quả cũ:
       python src/absa_models.py --eval-set test --models "" --ft-models phobert_ft_bilstm --append
"""
from __future__ import annotations

import argparse
import math
import os
import random
import re
import time
from collections import Counter
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support

ROOT = Path(__file__).resolve().parents[1]
ANN = ROOT / "data" / "annotation"
OUT = ROOT / "output" / "models"
CACHE = OUT / "cache"
PHOBERT = "vinai/phobert-base"

KHIA_CANH = ["Phòng", "Vệ sinh", "Nhân viên/Dịch vụ", "Vị trí", "Giá cả", "Ăn uống", "Tiện ích",
             "Không gian/Cảnh quan"]
M = len(KHIA_CANH)
NHAN = {"Rất tiêu cực": 0, "Tiêu cực": 1, "Trung tính": 2, "Tích cực": 3, "Rất tích cực": 4}
K = 5
MAX_TOK = 64

torch.set_num_threads(max(1, os.cpu_count() or 1))


def dat_seed(seed: int):
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)


# ----------------------------------------------------------------------------- dữ liệu
def doc_bo(bo: str) -> pd.DataFrame:
    """Đọc file gán nhãn của một bộ, ghép metadata của vế. Trả về bảng theo cặp."""
    d = pd.read_excel(ANN / f"{bo}_set.xlsx", sheet_name="GanNhan")
    d["clause_id"] = d["pair_id"].str.split("#").str[0]
    ve = pd.read_csv(ROOT / "data" / "processed" / "clauses.csv",
                     usecols=["clause_id", "review_id", "phan_khuc", "khu_vuc", "diem_review"])
    d = d.merge(ve, on="clause_id", how="left")
    d["bo"] = bo
    return d


def gom_theo_ve(d: pd.DataFrame) -> list[dict]:
    """Gom các cặp thành mẫu theo vế: nhãn cảm xúc cho từng khía cạnh (−1 = không có nhãn),
    nhãn 'có nhắc' (1 nếu cặp có nhãn cảm xúc hoặc là khía cạnh bị thiếu; 0 nếu Sai khía cạnh / không có)."""
    mau = []
    for cid, g in d.groupby("clause_id", sort=False):
        if g["nhan_cam_xuc"].eq("Bỏ qua").all():
            continue
        y = [-1] * M
        co = [0.0] * M
        for r in g.itertuples():
            k = KHIA_CANH.index(r.khia_canh)
            if r.nhan_cam_xuc in NHAN:
                y[k] = NHAN[r.nhan_cam_xuc]; co[k] = 1.0
            thieu = r.khia_canh_thieu if isinstance(r.khia_canh_thieu, str) else ""
            for t in filter(None, thieu.split("|")):
                if t in KHIA_CANH:
                    co[KHIA_CANH.index(t)] = 1.0
        r0 = g.iloc[0]
        mau.append({"clause_id": cid, "review_id": r0["review_id"], "ve": str(r0["ve"]), "y": y, "co": co,
                    "phan_khuc": r0["phan_khuc"], "khu_vuc": r0["khu_vuc"],
                    "sao": float(r0["diem_review"]) if pd.notna(r0["diem_review"]) else 3.0,
                    "pair_ids": {KHIA_CANH.index(r.khia_canh): r.pair_id for r in g.itertuples()}})
    return mau


# ----------------------------------------------------------------------------- PhoBERT
_tok = _bert = _seg = None


def phobert():
    global _tok, _bert, _seg
    if _tok is None:
        from transformers import AutoModel, AutoTokenizer
        from pyvi import ViTokenizer
        _tok = AutoTokenizer.from_pretrained(PHOBERT)
        _bert = AutoModel.from_pretrained(PHOBERT).eval()
        _seg = ViTokenizer.tokenize
    return _tok, _bert, _seg


def tach_tu(text: str) -> str:
    """Tách từ tiếng Việt cho PhoBERT (pyvi), chữ thường."""
    _, _, seg = phobert()
    return seg(re.sub(r"\s+", " ", text.lower()).strip())


def ma_hoa_subword(words: list[str]):
    """Mã hoá từng từ thành subword để biết subword nào thuộc từ nào."""
    tok, _, _ = phobert()
    ids, w_of = [tok.cls_token_id], [-1]
    for wi, w in enumerate(words):
        sub = tok.encode(w, add_special_tokens=False) or [tok.unk_token_id]
        for s in sub:
            if len(ids) >= MAX_TOK - 1:
                break
            ids.append(s); w_of.append(wi)
    ids.append(tok.sep_token_id); w_of.append(-1)
    return ids, w_of


def nhung_phobert(mau: list[dict], ten: str) -> list[dict]:
    """Tính (và lưu đệm) nhúng PhoBERT đóng băng cho từng vế."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"phobert_{ten}.pt"
    cache = torch.load(f) if f.exists() else {}
    can = [m for m in mau if m["clause_id"] not in cache]
    if can:
        tok, bert, _ = phobert()
        t0 = time.time()
        for i in range(0, len(can), 32):
            lo = can[i:i + 32]
            enc = [(m["clause_id"], ma_hoa_subword(tach_tu(m["ve"]).split())[0]) for m in lo]
            L = max(len(e[1]) for e in enc)
            ids = torch.full((len(enc), L), tok.pad_token_id)
            att = torch.zeros((len(enc), L), dtype=torch.long)
            for j, e in enumerate(enc):
                ids[j, :len(e[1])] = torch.tensor(e[1]); att[j, :len(e[1])] = 1
            with torch.no_grad():
                h = bert(input_ids=ids, attention_mask=att).last_hidden_state
            for j, e in enumerate(enc):
                cache[e[0]] = {"h": h[j, :len(e[1])].half().clone()}
        torch.save(cache, f)
        print(f"  nhúng PhoBERT {len(can)} vế ({ten}) trong {time.time() - t0:.0f}s")
    for m in mau:
        m["h"] = cache[m["clause_id"]]["h"]
    return mau


# ----------------------------------------------------------------------------- nhúng từ (BiLSTM thuần)
class TuVung:
    """Từ vựng từ (đã tách bằng pyvi) lấy từ bộ train; từ xuất hiện < min_freq lần -> <unk>."""
    PAD, UNK = 0, 1

    def __init__(self, mau: list[dict], min_freq: int = 2):
        dem = Counter(w for m in mau for w in m["tu"])
        self.itos = ["<pad>", "<unk>"] + sorted(w for w, c in dem.items() if c >= min_freq)
        self.stoi = {w: i for i, w in enumerate(self.itos)}

    def ma(self, words):
        return [self.stoi.get(w, self.UNK) for w in words[:MAX_TOK]] or [self.UNK]


def gan_tu(mau: list[dict]) -> list[dict]:
    for m in mau:
        m["tu"] = tach_tu(m["ve"]).split()
    return mau


# ----------------------------------------------------------------------------- batch
def tao_batch(lo: list[dict]):
    B = len(lo)
    L = max(len(m["h"]) for m in lo)
    h = torch.zeros(B, L, 768); mask = torch.zeros(B, L, dtype=torch.bool)
    Lw = max(len(m["w"]) for m in lo)
    w = torch.zeros(B, Lw, dtype=torch.long); mask_w = torch.zeros(B, Lw, dtype=torch.bool)
    for i, m in enumerate(lo):
        n = len(m["h"]); h[i, :n] = m["h"].float(); mask[i, :n] = True
        n = len(m["w"]); w[i, :n] = torch.tensor(m["w"]); mask_w[i, :n] = True
    return {"h": h, "mask": mask, "w": w, "mask_w": mask_w, "y": torch.tensor([m["y"] for m in lo])}


# ----------------------------------------------------------------------------- mô hình
class BiLSTMABSA(nn.Module):
    """Nhúng -> BiLSTM 2 lớp -> pooling trung bình -> 1 bộ phân loại 5 mức / khía cạnh.
    phobert=True: nhúng là đầu ra PhoBERT đóng băng (768 chiều); False: nhúng từ học từ đầu."""
    def __init__(self, phobert=True, n_vocab=0, d_emb=300, hidden=256, dropout=0.3):
        super().__init__()
        self.phobert = phobert
        self.emb = None if phobert else nn.Embedding(n_vocab, d_emb, padding_idx=TuVung.PAD)
        din = 768 if phobert else d_emb
        self.drop = nn.Dropout(dropout)
        self.lstm = nn.LSTM(din, hidden, num_layers=2, batch_first=True, bidirectional=True, dropout=dropout)
        self.heads = nn.Linear(2 * hidden, M * K)

    def forward(self, b):
        if self.phobert:
            x, mask = b["h"], b["mask"]
        else:
            x, mask = self.drop(self.emb(b["w"])), b["mask_w"]
        h, _ = self.lstm(x)
        m = mask.unsqueeze(-1).float()
        pooled = (h * m).sum(1) / m.sum(1)
        return {"logits": self.heads(self.drop(pooled)).view(-1, M, K)}

    def tinh_loss(self, out, b):
        y = b["y"]; ok = y >= 0
        return F.cross_entropy(out["logits"][ok], y[ok])

    def du_doan(self, out):
        return out["logits"].argmax(-1)


CAU_HINH = {
    "bilstm": lambda tv: BiLSTMABSA(phobert=False, n_vocab=len(tv.itos)),
    "phobert_bilstm": lambda tv: BiLSTMABSA(phobert=True),
}


# ----------------------------------------------------------------------------- đánh giá
def danh_gia(y_true, y_pred) -> dict:
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    p, r, f, _ = precision_recall_fscore_support(y_true, y_pred, labels=range(K), average="macro", zero_division=0)
    gop = lambda y: np.where(y < 2, 0, np.where(y == 2, 1, 2))
    return {"macro_p": p, "macro_r": r, "macro_f1": f, "acc": accuracy_score(y_true, y_pred),
            "acc_pm1": float(np.mean(np.abs(y_true - y_pred) <= 1)),
            "mae": float(np.mean(np.abs(y_true - y_pred))),
            "macro_f1_3": f1_score(gop(y_true), gop(y_pred), average="macro", zero_division=0),
            "acc_3": accuracy_score(gop(y_true), gop(y_pred)), "n": len(y_true)}


def du_doan_mau(model, mau, bs=64):
    model.eval(); y_t, y_p, ids = [], [], []
    with torch.no_grad():
        for i in range(0, len(mau), bs):
            lo = mau[i:i + bs]; b = tao_batch(lo)
            pred = model.du_doan(model(b))
            for j, m in enumerate(lo):
                for k in range(M):
                    if m["y"][k] >= 0:
                        y_t.append(m["y"][k]); y_p.append(int(pred[j, k])); ids.append(m["pair_ids"][k])
    return y_t, y_p, ids


def huan_luyen(ten, train, val, tv, seed, max_epoch=25, patience=5, lr=1e-3, bs=32):
    dat_seed(seed)
    model = CAU_HINH[ten](tv)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-2)
    best, best_state, chua = -1, None, 0
    for ep in range(max_epoch):
        model.train(); idx = np.random.permutation(len(train))
        for i in range(0, len(idx), bs):
            b = tao_batch([train[j] for j in idx[i:i + bs]])
            loss = model.tinh_loss(model(b), b)
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step()
        f1 = danh_gia(*du_doan_mau(model, val)[:2])["macro_f1"]
        if f1 > best:
            best, chua = f1, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            chua += 1
            if chua >= patience:
                break
    model.load_state_dict(best_state)
    return model, ep + 1, best


# ----------------------------------------------------------------------------- PhoBERT tinh chỉnh
TEN_KC = {k: k.replace("/", " và ").lower() for k in KHIA_CANH}


def cap_phobert(mau):
    """Chuyển mẫu theo vế thành cặp câu (khía cạnh, vế) cho PhoBERT tinh chỉnh."""
    tok, _, _ = phobert()
    out = []
    for m in mau:
        seg_ve = tach_tu(m["ve"])
        for k in range(M):
            if m["y"][k] >= 0:
                enc = tok(tach_tu(TEN_KC[KHIA_CANH[k]]), seg_ve, truncation=True, max_length=MAX_TOK)
                out.append((enc["input_ids"], m["y"][k], m["pair_ids"][k]))
    return out


class PhoBERTBiLSTM(nn.Module):
    """PhoBERT (tinh chỉnh) -> BiLSTM 2 lớp trên mọi token -> pooling trung bình có mặt nạ -> 5 lớp."""

    def __init__(self, hidden=256, dropout=0.3):
        super().__init__()
        from transformers import AutoModel
        self.enc = AutoModel.from_pretrained(PHOBERT)
        self.lstm = nn.LSTM(self.enc.config.hidden_size, hidden, num_layers=2, bidirectional=True,
                            batch_first=True, dropout=dropout)
        self.drop = nn.Dropout(dropout)
        self.head = nn.Linear(2 * hidden, K)

    def forward(self, input_ids, attention_mask):
        h = self.enc(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        dai = attention_mask.sum(1).cpu()
        goi = nn.utils.rnn.pack_padded_sequence(h, dai, batch_first=True, enforce_sorted=False)
        o, _ = self.lstm(goi)
        o, _ = nn.utils.rnn.pad_packed_sequence(o, batch_first=True, total_length=h.size(1))
        m = attention_mask.unsqueeze(-1).to(o.dtype)
        return self.head(self.drop((o * m).sum(1) / m.sum(1)))


def huan_luyen_phobert_ft(train, val, ev, seed, epochs=4, lr=2e-5, bs=16, tra_model=False, bilstm=False,
                          lr_dau=1e-3):
    """bilstm=False: PhoBERT tinh chỉnh (phân loại từ <s>); bilstm=True: PhoBERT tinh chỉnh + BiLSTM.
    lr áp cho PhoBERT; lr_dau áp cho BiLSTM + lớp phân loại (khởi tạo ngẫu nhiên nên cần lr lớn hơn)."""
    from transformers import AutoModelForSequenceClassification, get_linear_schedule_with_warmup
    tok, _, _ = phobert()
    dat_seed(seed)
    ten = "phobert_ft_bilstm" if bilstm else "phobert_ft"
    model = PhoBERTBiLSTM() if bilstm else AutoModelForSequenceClassification.from_pretrained(PHOBERT, num_labels=K)
    logit = (lambda ids, att: model(ids, att)) if bilstm else \
        (lambda ids, att: model(input_ids=ids, attention_mask=att).logits)
    tr, va, te = cap_phobert(train), cap_phobert(val), cap_phobert(ev)

    def batches(data, shuffle):
        idx = np.random.permutation(len(data)) if shuffle else np.arange(len(data))
        for i in range(0, len(idx), bs):
            lo = [data[j] for j in idx[i:i + bs]]
            L = max(len(x[0]) for x in lo)
            ids = torch.full((len(lo), L), tok.pad_token_id); att = torch.zeros_like(ids)
            for j, x in enumerate(lo):
                ids[j, :len(x[0])] = torch.tensor(x[0]); att[j, :len(x[0])] = 1
            yield ids, att, torch.tensor([x[1] for x in lo]), [x[2] for x in lo]

    def pred(data):
        model.eval(); yt, yp, ids_ = [], [], []
        with torch.no_grad():
            for ids, att, y, pid in batches(data, False):
                yp += logit(ids, att).argmax(-1).tolist(); yt += y.tolist(); ids_ += pid
        return yt, yp, ids_

    if bilstm:
        nhom = [{"params": model.enc.parameters(), "lr": lr},
                {"params": [p for n, p in model.named_parameters() if not n.startswith("enc.")], "lr": lr_dau}]
    else:
        nhom = model.parameters()
    opt = torch.optim.AdamW(nhom, lr=lr, weight_decay=1e-2)
    steps = epochs * math.ceil(len(tr) / bs)
    sch = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
    best, best_state, best_ep = -1, None, 0
    for ep in range(epochs):
        model.train()
        for ids, att, y, _ in batches(tr, True):
            loss = F.cross_entropy(logit(ids, att), y)
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sch.step()
        f1 = danh_gia(*pred(va)[:2])["macro_f1"]
        print(f"    {ten} seed {seed} epoch {ep + 1}: val macro-F1 {f1:.4f}", flush=True)
        if f1 > best:
            best, best_ep = f1, ep + 1
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    if tra_model:
        return model, best_ep, best
    return pred(te), best_ep, best


# ----------------------------------------------------------------------------- chạy thí nghiệm
def chia_val(mau, ty_le=0.15, seed=0):
    """Tách bộ kiểm định (validation) từ train THEO REVIEW để dừng sớm."""
    rv = sorted({m["review_id"] for m in mau})
    rng = np.random.default_rng(seed); rng.shuffle(rv)
    val_rv = set(rv[:int(len(rv) * ty_le)])
    return [m for m in mau if m["review_id"] not in val_rv], [m for m in mau if m["review_id"] in val_rv]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-set", default="dev", choices=["dev", "test"])
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--models", default=",".join(CAU_HINH))
    ap.add_argument("--ft-seeds", type=int, default=3, help="số lần chạy PhoBERT tinh chỉnh (0 = bỏ qua)")
    ap.add_argument("--ft-models", default="phobert_ft,phobert_ft_bilstm",
                    help="các biến thể PhoBERT tinh chỉnh: phobert_ft, phobert_ft_bilstm")
    ap.add_argument("--append", action="store_true",
                    help="giữ kết quả cũ, chỉ thay kết quả của các mô hình chạy lần này")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    print("Đọc dữ liệu…")
    train_all = gom_theo_ve(doc_bo("train"))
    ev = gom_theo_ve(doc_bo(args.eval_set))
    if not any(any(y >= 0 for y in m["y"]) for m in ev):
        raise SystemExit(f"Bộ {args.eval_set} chưa có nhãn – gán nhãn trước khi đánh giá.")
    train, val = chia_val(train_all)
    print(f"  train {len(train)} vế | val {len(val)} vế | {args.eval_set} {len(ev)} vế")
    nhung_phobert(train_all, "train"); nhung_phobert(ev, args.eval_set)
    gan_tu(train_all); gan_tu(ev)
    tv = TuVung(train)                       # từ vựng chỉ lấy từ phần train (không nhìn val/eval)
    for m in train_all + ev:
        m["w"] = tv.ma(m["tu"])
    print(f"  từ vựng BiLSTM: {len(tv.itos)} từ")

    ket_qua, du_doan_all = [], []
    f_kq = OUT / f"results_{args.eval_set}.csv"; f_dd = OUT / f"predictions_{args.eval_set}.csv"
    chay = [m for m in args.models.split(",") if m] + \
        ([m for m in args.ft_models.split(",") if m] if args.ft_seeds else [])
    if args.append and f_kq.exists():
        cu_kq, cu_dd = pd.read_csv(f_kq), pd.read_csv(f_dd)
        ket_qua = cu_kq[~cu_kq.model.isin(chay)].to_dict("records")
        du_doan_all = cu_dd[~cu_dd.model.isin(chay)].to_dict("records")
        print(f"  giữ kết quả cũ của: {sorted({r['model'] for r in ket_qua})}")

    def ghi(ten, seed, yt, yp, ids, ep, best, t0):
        kq = danh_gia(yt, yp) | {"model": ten, "seed": seed, "epochs": ep, "val_f1": best,
                                 "giay": round(time.time() - t0)}
        ket_qua.append(kq)
        du_doan_all.extend({"model": ten, "seed": seed, "pair_id": i, "y_true": a, "y_pred": b}
                           for i, a, b in zip(ids, yt, yp))
        print(f"  {ten:<15} seed {seed}: macro-F1 {kq['macro_f1']:.4f} acc {kq['acc']:.4f} "
              f"({ep} epoch, {kq['giay']}s)", flush=True)
        pd.DataFrame(ket_qua).to_csv(f_kq, index=False); pd.DataFrame(du_doan_all).to_csv(f_dd, index=False)

    for ten in [m for m in args.models.split(",") if m]:
        for seed in range(args.seeds):
            t0 = time.time()
            model, ep, best = huan_luyen(ten, train, val, tv, seed)
            ghi(ten, seed, *du_doan_mau(model, ev), ep, best, t0)
    for ten in [m for m in args.ft_models.split(",") if m]:
        for seed in range(args.ft_seeds):
            t0 = time.time()
            (yt, yp, ids), ep, best = huan_luyen_phobert_ft(train, val, ev, seed, bilstm=(ten == "phobert_ft_bilstm"))
            ghi(ten, seed, yt, yp, ids, ep, best, t0)
    print("Xong:", f_kq)


if __name__ == "__main__":
    main()
