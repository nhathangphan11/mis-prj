# Dashboard Power BI – Cảm nhận khách lưu trú Đà Nẵng theo khía cạnh

Dashboard nằm ở `powerbi/DaNang_ABSA.pbip`, dạng **Power BI Project**: một thư mục văn bản mà Power BI Desktop mở được như file `.pbix`.
Cả thư mục do `src/build_powerbi.py` sinh ra:

```bash
python3 src/build_powerbi.py
```

Chạy lại lệnh này sẽ ghi đè toàn bộ thư mục `powerbi/`. Nếu bạn đã sửa và lưu dashboard trong Power BI Desktop, đừng chạy lại lệnh.

## 1. Mở dashboard

1. Cài **Power BI Desktop** (miễn phí, chỉ có trên Windows). Nên dùng bản từ năm 2024 trở đi.
2. Tải repo về máy: nút **Code → Download ZIP** trên GitHub, rồi giải nén. Hoặc dùng `git clone`.
3. Mở file `powerbi/DaNang_ABSA.pbip`.
   - Nếu Power BI báo không mở được `.pbip`: vào **File → Options and settings → Options → Preview features**, bật **Power BI Project (.pbip) save option**, khởi động lại Power BI rồi mở lại file.
4. Bấm **Refresh** trên thanh Home để nạp dữ liệu.
   - Mặc định Power BI đọc 3 file CSV trực tiếp từ GitHub (repo public), nên không cần sửa đường dẫn.
   - Nếu Power BI hỏi cách đăng nhập (credentials), chọn **Anonymous → Connect**.
   - Nếu Power BI hỏi về Privacy level, chọn **Public**.
5. Nếu bản đồ không hiện: vào **Options → Security**, bật **Use Map and Filled Map visuals**. Nếu Power BI đề nghị nâng cấp lên **Azure Maps**, đồng ý.
6. Sau khi chỉnh xong, nên **File → Save as → .pbix** để có một file duy nhất, tiện nộp bài hoặc gửi đi.

### Dùng dữ liệu trên máy thay vì GitHub

Vào **Transform data → Edit parameters**, đổi tham số `ThuMucDuLieu` thành thư mục chứa các file CSV. Đường dẫn phải **kết thúc bằng dấu `\`**, ví dụ:

```
C:\Users\ban\mis-prj\output\tableau\
```

## 2. Mô hình dữ liệu

| Bảng | Nguồn | 1 dòng = | Ghi chú |
|---|---|---|---|
| **Cảm xúc** (bảng sự kiện) | `fact_khia_canh.csv` | 1 cặp (vế câu, khía cạnh) | 14.462 dòng. Chứa toàn bộ measure. |
| **Cơ sở** | `dim_co_so.csv` | 1 cơ sở lưu trú | 142 dòng, có phân khúc, khu vực, tọa độ và trọng số mẫu |
| **Review** | `dim_review.csv` | 1 review | 4.525 dòng, có ngày, sao và nội dung |

Quan hệ (nhiều–một, lọc một chiều):
- `Cảm xúc[placeId]` → `Cơ sở[placeId]`
- `Cảm xúc[review_id]` → `Review[review_id]`

Cột `Năm` gộp các năm 2014–2018 thành nhóm "≤2018", vì những năm này có ít review.

### Measure (bảng Cảm xúc)

| Measure | Công thức | Ý nghĩa |
|---|---|---|
| Số lượt nhắc | `COUNTROWS('Cảm xúc')` | số cặp (vế, khía cạnh) |
| Số cơ sở / Số review | `DISTINCTCOUNT(...)` | |
| Điểm cảm xúc TB | `AVERAGE('Cảm xúc'[Điểm cảm xúc])` | từ −2 (rất tiêu cực) đến +2 (rất tích cực) |
| % Tích cực / % Tiêu cực | `DIVIDE(CALCULATE(COUNTROWS('Cảm xúc'), 'Cảm xúc'[Cực tính] = "Tích cực"), [Số lượt nhắc])` | |
| **Điểm ròng** | `[% Tích cực] - [% Tiêu cực]` | **chỉ số chính**, từ −100% đến +100% |
| Điểm ròng (đủ dữ liệu) | `IF([Số lượt nhắc] >= 5, [Điểm ròng])` | dùng cho các heatmap |
| Điểm TB có trọng số | `DIVIDE(SUMX('Cảm xúc', [Điểm cảm xúc] * RELATED('Cơ sở'[Trọng số])), SUMX('Cảm xúc', RELATED('Cơ sở'[Trọng số])))` | ước lượng cho toàn thành phố theo mẫu phân tầng |
| Điểm Google TB | `AVERAGE('Cơ sở'[Điểm Google])` | |
| % do mô hình dự đoán | tỷ lệ cặp có `Nguồn nhãn` = "Mô hình dự đoán" | |
| Màu cột / Màu ô | `SWITCH` theo Điểm ròng → mã màu | thang đỏ → vàng → xanh, dùng để tô màu theo giá trị |

## 3. Ba trang báo cáo

| Trang | Nội dung |
|---|---|
| **Tổng quan** | Bộ lọc phân khúc, khu vực và nguồn nhãn. 5 thẻ KPI. Điểm ròng theo khía cạnh (cột tô màu theo điểm). Phân bố 5 mức cảm xúc (cột 100%). Điểm ròng theo năm. |
| **Phân khúc & khu vực** | Heatmap điểm ròng theo phân khúc × khía cạnh và khu vực × khía cạnh. Biểu đồ phân tán: điểm Google so với điểm cảm xúc, mỗi chấm là 1 cơ sở, cỡ chấm theo số lượt nhắc, màu theo phân khúc. |
| **Chi tiết cơ sở** | Bộ lọc khía cạnh, phân khúc và cơ sở. Bản đồ cơ sở. Ma trận cơ sở × khía cạnh. Bảng trích dẫn các vế câu khách viết. Bấm vào một ô bất kỳ để lọc bảng trích dẫn. |

Các visual lọc chéo lẫn nhau: bấm vào một cột, một ô hoặc một chấm sẽ lọc các visual khác trên cùng trang.

## 4. Nếu dự án không mở được hoặc một visual bị lỗi

Thư mục này được sinh tự động và **chưa được mở thử bằng Power BI Desktop**: máy tạo dự án chạy Linux, không cài được Power BI.
- **Một visual bị lỗi:** xóa visual đó rồi dựng lại bằng các trường và measure đã có sẵn ở khung Data. Mô tả mỗi visual nằm ở mục 3.
- **Cả dự án không mở được:** tạo file Power BI mới và làm theo 4 bước:
  1. **Get data → Text/CSV**, nạp 3 file `fact_khia_canh.csv`, `dim_co_so.csv` và `dim_review.csv`. Chọn File origin là **65001: Unicode (UTF-8)**.
  2. Ở **Model view**, nối `placeId` và `review_id` như mục 2.
  3. **New measure**, chép các công thức ở mục 2. Tên cột lúc này là tên gốc trong CSV, ví dụ `cuc_tinh` thay cho `Cực tính`, nên sửa tên cột trong công thức cho khớp.
  4. Dựng 3 trang theo mục 3.

### Số liệu để đối chiếu sau khi Refresh (không bật bộ lọc nào)

| Chỉ số | Giá trị đúng |
|---|---|
| Số cơ sở / Số review / Số lượt nhắc | 142 / 4.525 / 14.462 |
| Điểm ròng chung | +49% |
| Điểm TB có trọng số | +0,58 |
| Điểm ròng theo khía cạnh | Không gian/Cảnh quan +88%, Vị trí +74%, NV/DV +54%, Tiện ích +54%, Vệ sinh +47%, Ăn uống +45%, Giá cả +44%, Phòng +34% |
| Điểm ròng theo phân khúc | Homestay/Villa +70%, Khách sạn +45%, Căn hộ dịch vụ +39%, Nhà nghỉ +35%, Resort +35% |

Nếu Power BI ra số khác những giá trị trên, kiểm tra lại các quan hệ (mục 2) và bảng mã khi nạp CSV.

## 5. Lưu ý diễn giải

- **Nguồn nhãn:** 69% cặp do **PhoBERT tinh chỉnh dự đoán**. Trên bộ test, mô hình đạt macro-F1 0,72 và accuracy 0,85 (xem notebook 07). Phần còn lại là nhãn gán tay. Có thể lọc theo `Nguồn nhãn` để so sánh hai nguồn.
- **Khía cạnh do từ điển gán:** khoảng 11% cặp bị gán sai khía cạnh. Mô hình không phát hiện được những cặp này.
- **Toàn thành phố:** khi ước lượng chung cho cả Đà Nẵng, dùng **Điểm TB có trọng số**. Khi so sánh giữa các cơ sở với nhau, dùng chỉ số không trọng số.
- **Ô ít dữ liệu:** ô có dưới 5 lượt nhắc được để trống trong heatmap.
