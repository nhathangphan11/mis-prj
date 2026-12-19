"""Dự đoán cảm xúc 5 mức cho MỌI cặp (vế, khía cạnh) và xuất dữ liệu cho dashboard Streamlit.

Mô hình: PhoBERT tinh chỉnh (tốt nhất trong notebook 07), huấn luyện trên train + dev (đều đã có nhãn),
giữ 15% review làm validation để chọn epoch.
Cặp đã có nhãn người duyệt / LLM (train, dev, test) dùng NHÃN GÁN; các cặp còn lại dùng NHÃN DỰ ĐOÁN.
Cặp gán "Sai khía cạnh" / "Bỏ qua" bị loại khỏi dữ liệu cảm xúc.

Chạy:  python src/predict_all.py            -> output/dashboard/*.csv
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import absa_models as am

ROOT = am.ROOT
OUT = ROOT / "output" / "dashboard"
NHAN = {v: k for k, v in am.NHAN.items()}            # 0..4 -> tên nhãn
DIEM = {0: -2, 1: -1, 2: 0, 3: 1, 4: 2}
CUC = {0: "Tiêu cực", 1: "Tiêu cực", 2: "Trung tính", 3: "Tích cực", 4: "Tích cực"}


def tat_ca_cap() -> pd.DataFrame:
    c = pd.read_csv(ROOT / "data" / "processed" / "clauses.csv")
    p = c.assign(khia_canh=c.khia_canh.str.split("|")).explode("khia_canh")
    p = p[p.khia_canh.isin(am.KHIA_CANH)].copy()
    ma = {"Phòng": "PHONG", "Vệ sinh": "VESINH", "Nhân viên/Dịch vụ": "NHANVIEN", "Vị trí": "VITRI",
          "Giá cả": "GIA", "Ăn uống": "ANUONG", "Tiện ích": "TIENICH", "Không gian/Cảnh quan": "KHONGGIAN"}
    p["pair_id"] = p.clause_id + "#" + p.khia_canh.map(ma)
    return p.reset_index(drop=True)


def nhan_da_gan() -> pd.DataFrame:
    ds = []
    for bo in ["train", "dev", "test"]:
        d = pd.read_excel(am.ANN / f"{bo}_set.xlsx", sheet_name="GanNhan")
        ds.append(d[["pair_id", "nhan_cam_xuc", "nguon_nhan"]].assign(bo=bo))
    return pd.concat(ds, ignore_index=True)


def du_doan(model, cap: pd.DataFrame, bs=64):
    tok, _, _ = am.phobert()
    model.eval()
    enc = [tok(am.tach_tu(am.TEN_KC[k]), am.tach_tu(v), truncation=True, max_length=am.MAX_TOK)["input_ids"]
           for k, v in zip(cap.khia_canh, cap.ve)]
    nhan, tin = [], []
    t0 = time.time()
    with torch.no_grad():
        for i in range(0, len(enc), bs):
            lo = enc[i:i + bs]; L = max(map(len, lo))
            ids = torch.full((len(lo), L), tok.pad_token_id); att = torch.zeros_like(ids)
            for j, x in enumerate(lo):
                ids[j, :len(x)] = torch.tensor(x); att[j, :len(x)] = 1
            pr = torch.softmax(model(input_ids=ids, attention_mask=att).logits, -1)
            nhan += pr.argmax(-1).tolist(); tin += pr.max(-1).values.tolist()
            if i % (bs * 40) == 0:
                print(f"  {i}/{len(enc)} ({time.time() - t0:.0f}s)", flush=True)
    return np.array(nhan), np.array(tin)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    print("Huấn luyện PhoBERT tinh chỉnh trên train + dev…")
    mau = am.gom_theo_ve(am.doc_bo("train")) + am.gom_theo_ve(am.doc_bo("dev"))
    tr, va = am.chia_val(mau)
    model, ep, f1 = am.huan_luyen_phobert_ft(tr, va, va, seed=0, tra_model=True)
    print(f"  epoch tốt nhất {ep}, val macro-F1 {f1:.4f}")

    cap = tat_ca_cap()
    print(f"Dự đoán {len(cap)} cặp…")
    y, p = du_doan(model, cap)
    cap["nhan_du_doan"] = [NHAN[v] for v in y]
    cap["do_tin_cay"] = p.round(4)

    gan = nhan_da_gan()
    cap = cap.merge(gan, on="pair_id", how="left")
    co_gan = cap.nhan_cam_xuc.notna()
    cap["nhan"] = np.where(co_gan, cap.nhan_cam_xuc, cap.nhan_du_doan)
    cap["nguon_nhan"] = np.where(co_gan, "Gán nhãn (" + cap.bo.fillna("") + ")", "Mô hình dự đoán")
    cap = cap[cap.nhan.isin(am.NHAN)].copy()          # bỏ Sai khía cạnh / Bỏ qua
    cap["diem_cam_xuc"] = cap.nhan.map(am.NHAN).map(DIEM)
    cap["cuc_tinh"] = cap.nhan.map(am.NHAN).map(CUC)

    fact = cap[["pair_id", "clause_id", "review_id", "placeId", "khia_canh", "ve", "nhan", "diem_cam_xuc",
                "cuc_tinh", "nguon_nhan", "nhan_du_doan", "do_tin_cay"]]
    fact.to_csv(OUT / "fact_khia_canh.csv", index=False, encoding="utf-8-sig")

    h = pd.read_csv(ROOT / "output" / "sample" / "hotel_sample_final.csv")
    h = h[["placeId", "title", "phan_khuc", "khu_vuc", "phuong", "categoryName", "hotelStars", "totalScore",
           "reviewsCount", "trong_so", "lat", "lng", "address", "url"]]
    h.to_csv(OUT / "dim_co_so.csv", index=False, encoding="utf-8-sig")

    r = pd.read_csv(ROOT / "data" / "processed" / "reviews_clean.csv")
    r = r[["review_id", "placeId", "ngay", "diem", "diem_phong", "diem_dich_vu", "diem_vi_tri", "so_tu", "text"]]
    r.to_csv(OUT / "dim_review.csv", index=False, encoding="utf-8-sig")

    # bảng tổng hợp sẵn: cơ sở × khía cạnh
    g = fact.groupby(["placeId", "khia_canh"])
    agg = pd.DataFrame({"so_luot_nhac": g.size(), "diem_tb": g.diem_cam_xuc.mean().round(3),
                        "ty_le_tich_cuc": g.cuc_tinh.apply(lambda s: (s == "Tích cực").mean()).round(3),
                        "ty_le_tieu_cuc": g.cuc_tinh.apply(lambda s: (s == "Tiêu cực").mean()).round(3)}).reset_index()
    agg["diem_rong"] = (agg.ty_le_tich_cuc - agg.ty_le_tieu_cuc).round(3)
    agg.to_csv(OUT / "agg_co_so_khia_canh.csv", index=False, encoding="utf-8-sig")

    print(f"Xong: {len(fact)} cặp cảm xúc ({(fact.nguon_nhan == 'Mô hình dự đoán').mean():.0%} dự đoán), "
          f"{h.shape[0]} cơ sở, {r.shape[0]} review -> {OUT}")
    print(fact.nhan.value_counts().to_string())


if __name__ == "__main__":
    main()
