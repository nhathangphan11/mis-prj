"""Mô hình phân tích cảm xúc theo khía cạnh (ABSA) – thang 5 mức.

Theo bài: T. K. Tran, P. Tran, "Aspect-Based Sentiment Analysis in Ho Chi Minh City Hotel Reviews Using
Aspect-Conditioned BiLSTM With Cross-Aspect Attention and Ordinal Regression", IEEE Access, vol. 14, 2026.

Các mô hình:
  - phobert_bilstm   : PhoBERT (đóng băng) -> BiLSTM 2 lớp -> pooling trung bình -> 1 bộ phân loại / khía cạnh
                       (baseline "PhoBERT-BiLSTM" của bài).
  - phobert_cnn_bilstm: PhoBERT (đóng băng) -> CNN -> BiLSTM -> pooling trung bình -> bộ phân loại / khía cạnh
                       (baseline "PhoBERT + CNN-BiLSTM" của bài).
  - ac_bilstm        : AC-BiLSTM của bài: PhoBERT + nhúng khoảng cách + nhúng metadata -> BiLSTM ->
                       cổng theo khía cạnh -> chú ý đa đầu theo khía cạnh -> chú ý chéo khía cạnh ->
                       hồi quy thứ bậc CORAL + 2 nhiệm vụ phụ (có nhắc khía cạnh, điểm sao review).
      biến thể bỏ thành phần (ablation): ac_no_cross, ac_no_mha, ac_no_ord, ac_no_gate.
  - phobert_ft       : tinh chỉnh toàn bộ PhoBERT, đầu vào cặp câu "khía cạnh </s> vế" (baseline mạnh).

Khác biệt so với bài (do giới hạn dữ liệu / máy):
  - Đơn vị là VẾ (mệnh đề), không phải cả review; nhãn theo cặp (vế, khía cạnh), 8 khía cạnh.
  - PhoBERT được ĐÓNG BĂNG trong các mô hình BiLSTM (máy chỉ có CPU); bài tinh chỉnh cả PhoBERT.
  - Không dùng nhúng cú pháp phụ thuộc (VnCoreNLP cần Java) và không tiền huấn luyện tương phản
    (không có kho dữ liệu gán nhãn yếu); trọng số các loss còn lại giữ như bài.
  - Metadata: phân khúc + khu vực (bài: loại cơ sở, tỉnh, nền tảng).

Chạy:  python src/absa_models.py --eval-set dev --seeds 5
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import time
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


# ----------------------------------------------------------------------------- từ khoá khía cạnh (khoảng cách)
def tu_khoa_khia_canh() -> set[str]:
    """Lấy từ khoá khía cạnh trong từ điển của notebook 04 (để tính khoảng cách tới từ khía cạnh)."""
    nb = json.loads((ROOT / "notebooks" / "04_aspect_clauses.ipynb").read_text(encoding="utf-8"))
    src = next("".join(c["source"]) for c in nb["cells"] if "".join(c["source"]).startswith("TU_DIEN = {"))
    ns: dict = {}
    exec(src.split("# Mẫu riêng")[0], {}, ns)
    return {t.lower() for ds in ns["TU_DIEN"].values() for t in ds}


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
    """Tính (và lưu đệm) nhúng PhoBERT đóng băng cho từng vế + khoảng cách tới từ khía cạnh."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"phobert_{ten}.pt"
    if f.exists():
        cache = torch.load(f)
    else:
        cache = {}
    tk = tu_khoa_khia_canh()
    can = [m for m in mau if m["clause_id"] not in cache]
    if can:
        tok, bert, _ = phobert()
        t0 = time.time()
        for i in range(0, len(can), 32):
            lo = can[i:i + 32]
            enc = []
            for m in lo:
                words = tach_tu(m["ve"]).split()
                ids, w_of = ma_hoa_subword(words)
                # khoảng cách (theo từ) tới từ khía cạnh gần nhất; không có -> 20
                vt = [j for j, w in enumerate(words) if w.replace("_", " ") in tk]
                dist_w = [min((abs(j - p) for p in vt), default=20) for j in range(len(words))]
                dist = [0 if w < 0 else min(dist_w[w], 20) for w in w_of]
                enc.append((m["clause_id"], ids, dist))
            L = max(len(e[1]) for e in enc)
            ids = torch.full((len(enc), L), tok.pad_token_id)
            att = torch.zeros((len(enc), L), dtype=torch.long)
            for j, e in enumerate(enc):
                ids[j, :len(e[1])] = torch.tensor(e[1]); att[j, :len(e[1])] = 1
            with torch.no_grad():
                h = bert(input_ids=ids, attention_mask=att).last_hidden_state
            for j, e in enumerate(enc):
                n = len(e[1])
                cache[e[0]] = {"h": h[j, :n].half().clone(), "dist": torch.tensor(e[2])}
        torch.save(cache, f)
        print(f"  nhúng PhoBERT {len(can)} vế ({ten}) trong {time.time() - t0:.0f}s")
    for m in mau:
        m["h"] = cache[m["clause_id"]]["h"]; m["dist"] = cache[m["clause_id"]]["dist"]
    return mau


# ----------------------------------------------------------------------------- batch
class Meta:
    def __init__(self, mau):
        self.pk = {v: i for i, v in enumerate(sorted({m["phan_khuc"] for m in mau}))}
        self.kv = {v: i for i, v in enumerate(sorted({str(m["khu_vuc"]) for m in mau}))}

    def ma(self, m):
        return self.pk.get(m["phan_khuc"], 0), self.kv.get(str(m["khu_vuc"]), 0)


def tao_batch(lo: list[dict], meta: Meta):
    L = max(len(m["h"]) for m in lo)
    B = len(lo)
    h = torch.zeros(B, L, 768); mask = torch.zeros(B, L, dtype=torch.bool); dist = torch.full((B, L), 20)
    for i, m in enumerate(lo):
        n = len(m["h"]); h[i, :n] = m["h"].float(); mask[i, :n] = True; dist[i, :n] = m["dist"]
    pk, kv = zip(*(meta.ma(m) for m in lo))
    return {"h": h, "mask": mask, "dist": dist, "pk": torch.tensor(pk), "kv": torch.tensor(kv),
            "y": torch.tensor([m["y"] for m in lo]), "co": torch.tensor([m["co"] for m in lo]),
            "sao": torch.tensor([(m["sao"] - 3) / 2 for m in lo])}


# ----------------------------------------------------------------------------- mô hình
def sinusoid(dist: torch.Tensor, d: int = 50) -> torch.Tensor:
    pos = dist.float().unsqueeze(-1)
    i = torch.arange(0, d, 2, dtype=torch.float)
    div = torch.pow(10000.0, i / d)
    out = torch.zeros(*dist.shape, d)
    out[..., 0::2] = torch.sin(pos / div); out[..., 1::2] = torch.cos(pos / div)
    return out


class DauCoral(nn.Module):
    """CORAL: một vector trọng số chung + K-1 ngưỡng."""
    def __init__(self, d):
        super().__init__()
        self.w = nn.Linear(d, 1, bias=False)
        self.b = nn.Parameter(torch.arange(K - 1, 0, -1).float() / (K - 1))

    def forward(self, z):
        return self.w(z) + self.b          # (..., K-1) logits của P(y > j)

    @staticmethod
    def loss(logits, y):
        t = (y.unsqueeze(-1) > torch.arange(K - 1)).float()
        return F.binary_cross_entropy_with_logits(logits, t, reduction="sum") / max(1, len(y))

    @staticmethod
    def du_doan(logits):
        return (torch.sigmoid(logits) > 0.5).sum(-1)


class BiLSTMBaseline(nn.Module):
    """PhoBERT-BiLSTM (cnn=False) hoặc PhoBERT+CNN-BiLSTM (cnn=True); 1 bộ phân loại / khía cạnh."""
    def __init__(self, cnn=False, hidden=256, dropout=0.3):
        super().__init__()
        self.cnn = nn.Conv1d(768, 256, 3, padding=1) if cnn else None
        din = 256 if cnn else 768
        self.lstm = nn.LSTM(din, hidden, num_layers=2, batch_first=True, bidirectional=True, dropout=dropout)
        self.drop = nn.Dropout(dropout)
        self.heads = nn.Linear(2 * hidden, M * K)

    def forward(self, b):
        x = b["h"]
        if self.cnn is not None:
            x = F.relu(self.cnn(x.transpose(1, 2))).transpose(1, 2)
        h, _ = self.lstm(x)
        m = b["mask"].unsqueeze(-1).float()
        pooled = (h * m).sum(1) / m.sum(1)
        return {"logits": self.heads(self.drop(pooled)).view(-1, M, K)}

    def tinh_loss(self, out, b):
        y = b["y"]; ok = y >= 0
        return F.cross_entropy(out["logits"][ok], y[ok])

    def du_doan(self, out):
        return out["logits"].argmax(-1)


class ACBiLSTM(nn.Module):
    """AC-BiLSTM (Tran & Tran, 2026) – xem mục III.B của bài."""
    def __init__(self, n_pk, n_kv, hidden=256, d_a=200, d_e=128, heads=8, d_r=256, dropout=0.3,
                 gate=True, mha=True, cross=True, ordinal=True):
        super().__init__()
        self.gate, self.mha, self.cross, self.ordinal = gate, mha, cross, ordinal
        self.emb_pk = nn.Embedding(n_pk, 50); self.emb_kv = nn.Embedding(n_kv, 50)   # metadata d_c = 100
        self.aspect = nn.Parameter(torch.randn(M, d_a) * 0.02)                         # a_k
        self.lstm = nn.LSTM(768 + 50 + 100, hidden, batch_first=True, bidirectional=True)
        dh = 2 * hidden
        self.drop = nn.Dropout(dropout)
        self.Wg = nn.Linear(d_a, dh)                                                   # cổng theo khía cạnh
        self.H, self.de = heads, d_e
        self.Wh = nn.Linear(dh, heads * d_e, bias=False)
        self.Ua = nn.Linear(d_a, heads * d_e, bias=False)
        self.Uc = nn.Linear(100, heads * d_e)
        self.v = nn.Parameter(torch.randn(heads, d_e) * 0.02)
        self.Wo = nn.Linear(heads * dh if mha else dh, d_r)
        self.q, self.k, self.vv = (nn.Linear(d_r, d_r) for _ in range(3))
        self.ln = nn.LayerNorm(d_r)
        self.coral = DauCoral(d_r) if ordinal else None
        self.ce = None if ordinal else nn.Linear(d_r, K)
        self.pres = nn.Linear(d_r, 1)
        self.rate = nn.Linear(d_r, 1)
        self.last_cross_attn = None

    def forward(self, b):
        mask = b["mask"]; B, L = mask.shape
        c = torch.cat([self.emb_pk(b["pk"]), self.emb_kv(b["kv"])], -1)               # B x 100
        x = torch.cat([b["h"], sinusoid(b["dist"]), c.unsqueeze(1).expand(B, L, 100)], -1)
        h, _ = self.lstm(self.drop(x))                                                 # B x L x dh
        a = self.aspect                                                                # M x d_a
        if self.gate:
            g = torch.sigmoid(self.Wg(a))                                              # M x dh
            ht = h.unsqueeze(1) * g.view(1, M, 1, -1)                                  # B x M x L x dh
        else:
            ht = h.unsqueeze(1).expand(B, M, L, h.shape[-1])
        mk = mask.view(B, 1, L)
        if self.mha:
            e = torch.tanh(self.Wh(ht).view(B, M, L, self.H, self.de)
                           + self.Ua(a).view(1, M, 1, self.H, self.de)
                           + self.Uc(c).view(B, 1, 1, self.H, self.de))
            e = (e * self.v).sum(-1)                                                   # B x M x L x H
            e = e.masked_fill(~mk.unsqueeze(-1), -1e9)
            alpha = e.softmax(2)
            r = torch.einsum("bmlh,bmld->bmhd", alpha, ht).reshape(B, M, -1)           # B x M x H*dh
        else:
            mf = mk.unsqueeze(-1).float()
            r = (ht * mf).sum(2) / mf.sum(2)
        r = self.Wo(self.drop(r))                                                      # B x M x d_r
        if self.cross:
            q, k, v = self.q(r), self.k(r), self.vv(r)
            att = (q @ k.transpose(1, 2) / math.sqrt(r.shape[-1])).softmax(-1)          # B x M x M
            self.last_cross_attn = att.detach()
            z = self.ln(r + att @ v)
        else:
            z = r
        out = {"z": z, "pres": self.pres(z).squeeze(-1), "rate": self.rate(z.mean(1)).squeeze(-1)}
        out["logits"] = self.coral(z) if self.ordinal else self.ce(z)
        return out

    def tinh_loss(self, out, b, lam=(1.0, 0.5, 0.2)):
        y = b["y"]; ok = y >= 0
        if self.ordinal:
            l_main = DauCoral.loss(out["logits"][ok], y[ok])
        else:
            l_main = F.cross_entropy(out["logits"][ok], y[ok])
        l_pres = F.binary_cross_entropy_with_logits(out["pres"], b["co"])
        l_rate = F.mse_loss(out["rate"], b["sao"])
        return lam[0] * l_main + lam[1] * l_pres + lam[2] * l_rate

    def du_doan(self, out):
        return DauCoral.du_doan(out["logits"]) if self.ordinal else out["logits"].argmax(-1)


CAU_HINH = {
    "phobert_bilstm": lambda meta: BiLSTMBaseline(cnn=False),
    "phobert_cnn_bilstm": lambda meta: BiLSTMBaseline(cnn=True),
    "ac_bilstm": lambda meta: ACBiLSTM(len(meta.pk), len(meta.kv)),
    "ac_no_cross": lambda meta: ACBiLSTM(len(meta.pk), len(meta.kv), cross=False),
    "ac_no_mha": lambda meta: ACBiLSTM(len(meta.pk), len(meta.kv), mha=False),
    "ac_no_ord": lambda meta: ACBiLSTM(len(meta.pk), len(meta.kv), ordinal=False),
    "ac_no_gate": lambda meta: ACBiLSTM(len(meta.pk), len(meta.kv), gate=False),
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


def du_doan_mau(model, mau, meta, bs=64):
    model.eval(); y_t, y_p, ids = [], [], []
    with torch.no_grad():
        for i in range(0, len(mau), bs):
            lo = mau[i:i + bs]; b = tao_batch(lo, meta)
            pred = model.du_doan(model(b))
            for j, m in enumerate(lo):
                for k in range(M):
                    if m["y"][k] >= 0:
                        y_t.append(m["y"][k]); y_p.append(int(pred[j, k])); ids.append(m["pair_ids"][k])
    return y_t, y_p, ids


def huan_luyen(ten, train, val, meta, seed, max_epoch=25, patience=5, lr=1e-3, bs=32):
    dat_seed(seed)
    model = CAU_HINH[ten](meta)
    if getattr(model, "coral", None) is not None:
        # khởi tạo ngưỡng CORAL theo phân bố nhãn của train: b_j = logit P(y > j)
        y = np.array([v for m in train for v in m["y"] if v >= 0])
        p = np.clip([(y > j).mean() for j in range(K - 1)], 0.01, 0.99)
        model.coral.b.data = torch.tensor(np.log(p / (1 - p)), dtype=torch.float)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-2)
    best, best_state, chua = -1, None, 0
    for ep in range(max_epoch):
        model.train(); idx = np.random.permutation(len(train))
        for i in range(0, len(idx), bs):
            b = tao_batch([train[j] for j in idx[i:i + bs]], meta)
            loss = model.tinh_loss(model(b), b)
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step()
        f1 = danh_gia(*du_doan_mau(model, val, meta)[:2])["macro_f1"]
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


def huan_luyen_phobert_ft(train, val, ev, seed, epochs=4, lr=2e-5, bs=16):
    from transformers import AutoModelForSequenceClassification, get_linear_schedule_with_warmup
    tok, _, _ = phobert()
    dat_seed(seed)
    model = AutoModelForSequenceClassification.from_pretrained(PHOBERT, num_labels=K)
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
                yp += model(input_ids=ids, attention_mask=att).logits.argmax(-1).tolist(); yt += y.tolist(); ids_ += pid
        return yt, yp, ids_

    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-2)
    steps = epochs * math.ceil(len(tr) / bs)
    sch = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
    best, best_state, best_ep = -1, None, 0
    for ep in range(epochs):
        model.train()
        for ids, att, y, _ in batches(tr, True):
            loss = F.cross_entropy(model(input_ids=ids, attention_mask=att).logits, y)
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sch.step()
        f1 = danh_gia(*pred(va)[:2])["macro_f1"]
        print(f"    phobert_ft seed {seed} epoch {ep + 1}: val macro-F1 {f1:.4f}", flush=True)
        if f1 > best:
            best, best_ep = f1, ep + 1
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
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
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    print("Đọc dữ liệu…")
    train_all = gom_theo_ve(doc_bo("train"))
    ev = gom_theo_ve(doc_bo(args.eval_set))
    if not any(any(y >= 0 for y in m["y"]) for m in ev):
        raise SystemExit(f"Bộ {args.eval_set} chưa có nhãn – gán nhãn trước khi đánh giá.")
    train, val = chia_val(train_all)
    print(f"  train {len(train)} vế | val {len(val)} vế | {args.eval_set} {len(ev)} vế")
    meta = Meta(train_all + ev)
    nhung_phobert(train_all, "train"); nhung_phobert(ev, args.eval_set)

    ket_qua, du_doan_all = [], []
    f_kq = OUT / f"results_{args.eval_set}.csv"; f_dd = OUT / f"predictions_{args.eval_set}.csv"
    for ten in [m for m in args.models.split(",") if m]:
        for seed in range(args.seeds):
            t0 = time.time()
            model, ep, best = huan_luyen(ten, train, val, meta, seed)
            yt, yp, ids = du_doan_mau(model, ev, meta)
            kq = danh_gia(yt, yp) | {"model": ten, "seed": seed, "epochs": ep, "val_f1": best,
                                     "giay": round(time.time() - t0)}
            ket_qua.append(kq)
            du_doan_all += [{"model": ten, "seed": seed, "pair_id": i, "y_true": a, "y_pred": b}
                            for i, a, b in zip(ids, yt, yp)]
            print(f"  {ten:<20} seed {seed}: macro-F1 {kq['macro_f1']:.4f} acc {kq['acc']:.4f} "
                  f"({ep} epoch, {kq['giay']}s)", flush=True)
            if ten == "ac_bilstm" and seed == 0:
                torch.save(model.state_dict(), OUT / "ac_bilstm_seed0.pt")
            pd.DataFrame(ket_qua).to_csv(f_kq, index=False); pd.DataFrame(du_doan_all).to_csv(f_dd, index=False)
    for seed in range(args.ft_seeds):
        t0 = time.time()
        (yt, yp, ids), ep, best = huan_luyen_phobert_ft(train, val, ev, seed)
        kq = danh_gia(yt, yp) | {"model": "phobert_ft", "seed": seed, "epochs": ep, "val_f1": best,
                                 "giay": round(time.time() - t0)}
        ket_qua.append(kq)
        du_doan_all += [{"model": "phobert_ft", "seed": seed, "pair_id": i, "y_true": a, "y_pred": b}
                        for i, a, b in zip(ids, yt, yp)]
        print(f"  phobert_ft seed {seed}: macro-F1 {kq['macro_f1']:.4f} acc {kq['acc']:.4f} ({kq['giay']}s)", flush=True)
        pd.DataFrame(ket_qua).to_csv(f_kq, index=False); pd.DataFrame(du_doan_all).to_csv(f_dd, index=False)
    print("Xong:", f_kq)


if __name__ == "__main__":
    main()
