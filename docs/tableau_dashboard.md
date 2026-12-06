# Dashboard Tableau – Cảm nhận khách lưu trú Đà Nẵng theo khía cạnh

Hướng dẫn dựng dashboard từ dữ liệu `output/tableau/` (do `src/predict_all.py` tạo).
Dùng được với Tableau Desktop / Tableau Public (miễn phí).

## 1. Tạo dữ liệu

```bash
python3 src/predict_all.py
```

Script làm 3 việc:
1. Tinh chỉnh PhoBERT trên train và dev. Đây là mô hình tốt nhất ở notebook 07.
2. Dự đoán cảm xúc 5 mức cho mọi cặp (vế, khía cạnh) trong `data/processed/clauses.csv`.
3. Lấy nhãn có sẵn cho các cặp đã gán (train/dev/test) và dùng nhãn dự đoán cho các cặp còn lại. Cặp gán "Sai khía cạnh" hoặc "Bỏ qua" bị loại.

| File | Mức chi tiết | Cột chính |
|---|---|---|
| `fact_khia_canh.csv` | 1 dòng = 1 cặp (vế, khía cạnh) | `pair_id`, `review_id`, `placeId`, `khia_canh`, `ve`, `nhan` (5 mức), `diem_cam_xuc` (−2…+2), `cuc_tinh` (3 mức), `nguon_nhan`, `do_tin_cay` |
| `dim_co_so.csv` | 1 dòng = 1 cơ sở (141) | `placeId`, `title`, `phan_khuc`, `khu_vuc`, `phuong`, `hotelStars`, `totalScore`, `reviewsCount`, `trong_so`, `lat`, `lng` |
| `dim_review.csv` | 1 dòng = 1 review | `review_id`, `placeId`, `ngay`, `diem` (sao), `text` |
| `agg_co_so_khia_canh.csv` | cơ sở × khía cạnh (tổng hợp sẵn) | `so_luot_nhac`, `diem_tb`, `ty_le_tich_cuc`, `ty_le_tieu_cuc`, `diem_rong` |

## 2. Mô hình dữ liệu trong Tableau

**Data Source → kéo `fact_khia_canh.csv` vào**, rồi tạo **Relationship** (không dùng Join):
- `fact_khia_canh.placeId` = `dim_co_so.placeId`
- `fact_khia_canh.review_id` = `dim_review.review_id`

Thiết lập kiểu dữ liệu:
- `lat`, `lng` → Geographic Role là Latitude / Longitude.
- `ngay` → Date.
- `khia_canh`, `nhan`, `cuc_tinh`, `phan_khuc`, `khu_vuc` → Dimension.

`agg_co_so_khia_canh.csv` là nguồn **riêng**, chỉ dùng khi cần bảng nhanh. Các trường tính toán dưới đây đều tính được từ `fact_khia_canh`.

## 3. Trường tính toán (Calculated Fields)

| Tên | Công thức | Ý nghĩa |
|---|---|---|
| `Số lượt nhắc` | `COUNT([pair_id])` | số lần khía cạnh được nhắc |
| `Điểm cảm xúc TB` | `AVG([diem_cam_xuc])` | −2…+2 |
| `% Tích cực` | `SUM(IIF([cuc_tinh]="Tích cực",1,0)) / COUNT([pair_id])` | định dạng % |
| `% Tiêu cực` | `SUM(IIF([cuc_tinh]="Tiêu cực",1,0)) / COUNT([pair_id])` | định dạng % |
| `Điểm ròng (NSS)` | `[% Tích cực] - [% Tiêu cực]` | −100%…+100%, chỉ số chính |
| `Điểm TB có trọng số` | `SUM([diem_cam_xuc]*[trong_so]) / SUM([trong_so])` | ước lượng cho **toàn thành phố**, có tính trọng số chọn mẫu phân tầng |
| `Nhãn thứ tự` | `CASE [nhan] WHEN "Rất tiêu cực" THEN 1 WHEN "Tiêu cực" THEN 2 WHEN "Trung tính" THEN 3 WHEN "Tích cực" THEN 4 ELSE 5 END` | sắp xếp màu 5 mức |
| `Đủ dữ liệu` | `[Số lượt nhắc] >= 5` | lọc cơ sở/khía cạnh quá ít lượt nhắc |
| `Năm-Quý` | `DATETRUNC('quarter',[ngay])` | xu hướng theo thời gian |

**Màu:** thang phân kỳ đỏ → xám → xanh cho 5 mức hoặc cho `Điểm ròng`. Đặt tâm ở 0.

## 4. Các sheet

| # | Sheet | Cách dựng |
|---|---|---|
| S1 | **KPI** | 4 thẻ số: số cơ sở, số review, số lượt nhắc khía cạnh, `Điểm ròng` chung |
| S2 | **Điểm ròng theo khía cạnh** | Cột ngang: Rows = `khia_canh`, Columns = `Điểm ròng`, sắp xếp giảm dần, màu theo `Điểm ròng` |
| S3 | **Phân bố 5 mức** | Cột chồng 100%: Rows = `khia_canh`, Columns = `% of total COUNT(pair_id)` (Compute using Table Across), Color = `nhan` (sắp theo `Nhãn thứ tự`) |
| S4 | **Heatmap phân khúc × khía cạnh** | Rows = `phan_khuc`, Columns = `khia_canh`, Color = `Điểm ròng`, Label = `Điểm ròng`; lọc `Đủ dữ liệu` |
| S5 | **Heatmap khu vực × khía cạnh** | như S4, Rows = `khu_vuc` |
| S6 | **Bản đồ cơ sở** | `lng`/`lat`, Detail = `title`, Size = `Số lượt nhắc`, Color = `Điểm ròng`; tooltip: phân khúc, sao Google, điểm ròng |
| S7 | **Xếp hạng cơ sở** | Bảng: Rows = `title`, Columns = `khia_canh`, ô = `Điểm ròng` (màu), lọc `Đủ dữ liệu`; sắp theo điểm chung |
| S8 | **Sao Google vs cảm xúc** | Scatter: X = `AVG(diem)` (sao review), Y = `Điểm cảm xúc TB`, mỗi điểm = 1 cơ sở, Color = `phan_khuc` |
| S9 | **Xu hướng theo thời gian** | Line: Columns = `Năm-Quý`, Rows = `Điểm ròng`, Color = `khia_canh` (chỉ hiện 3–4 khía cạnh chính) |
| S10 | **Trích dẫn review** | Bảng văn bản: `ve`, `nhan`, `title`, `ngay`; dùng làm đích của action filter |

## 5. Ba dashboard

1. **Tổng quan**: S1 ở trên cùng, S2 bên trái, S3 bên phải, S9 ở dưới. Filter `phan_khuc`, `khu_vuc`, `ngay` áp dụng cho tất cả sheet.
2. **So sánh phân khúc / khu vực**: S4, S5 và S8. Thêm action: click một ô heatmap thì lọc S10 theo phân khúc (hoặc khu vực) và khía cạnh đó, để xem các câu khách viết.
3. **Chi tiết cơ sở**: S6 và S7. Thêm action:
   - click một cơ sở trên bản đồ thì highlight cơ sở đó ở S7 và lọc S10;
   - dùng thêm parameter `Chọn khía cạnh` để đổi màu bản đồ theo từng khía cạnh.

**Gợi ý trình bày:**
- Kích thước 1366×768 (Fixed).
- Tiêu đề mỗi sheet ghi rõ đơn vị, ví dụ "Điểm ròng = %tích cực − %tiêu cực".
- Tooltip nên ghi `Số lượt nhắc`, để người xem biết ô nào có ít dữ liệu.

## 6. Lưu ý diễn giải (ghi trên dashboard hoặc trong báo cáo)

- **Nguồn nhãn:**
  - Các cặp đã có nhãn dùng nhãn đó (`nguon_nhan` = "Gán nhãn (…)").
  - Các cặp còn lại là **dự đoán của PhoBERT tinh chỉnh**. Trên bộ test, mô hình này đạt macro-F1 ≈ 0,73 và accuracy ≈ 0,85 (xem notebook 07).
  - Có thể lọc `nguon_nhan` để so sánh hai nguồn.
- **Khía cạnh do từ điển gán:** khoảng 11% cặp gán nhầm khía cạnh. Mô hình chỉ đoán cảm xúc, không phát hiện được cặp gán nhầm khía cạnh, nên một phần cặp dự đoán là nhiễu.
- **Ước lượng toàn thành phố:** dùng `Điểm TB có trọng số` (theo `trong_so` của mẫu phân tầng). Khi so sánh giữa các cơ sở thì dùng chỉ số không trọng số.
- **Ô có ít lượt nhắc** (< 5) không đủ tin cậy. Lọc bằng `Đủ dữ liệu`.
