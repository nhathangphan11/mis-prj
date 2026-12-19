# Dashboard Streamlit – Cảm nhận khách lưu trú Đà Nẵng theo khía cạnh

Ứng dụng web nằm ở `dashboard/app.py`. Dữ liệu lấy từ `output/dashboard/*.csv`: các cặp (vế, khía cạnh) có cảm xúc, thông tin cơ sở và review, do `src/predict_all.py` tạo.

## 1. Chạy trên máy

Cần Python 3.10 trở lên.

```bash
pip install -r requirements.txt
```

```bash
streamlit run dashboard/app.py
```

Trình duyệt tự mở trang http://localhost:8501.

## 2. Đưa lên web miễn phí (Streamlit Community Cloud)

Repo đang public nên có thể dùng gói miễn phí.

1. Vào https://share.streamlit.io và đăng nhập bằng tài khoản GitHub.
2. Chọn **Create app → Deploy a public app from GitHub**, rồi điền:
   - Repository: `nhathangphan11/mis-prj`
   - Branch: `main`
   - Main file path: `dashboard/app.py`
3. Bấm **Deploy**. Streamlit tự cài các thư viện trong `requirements.txt`. Sau 2–3 phút bạn sẽ có một link dạng `https://<tên>.streamlit.app` để gửi người khác xem.

Mỗi lần đẩy code hoặc dữ liệu mới lên `main`, app sẽ tự cập nhật.

## 3. Nội dung

**Bộ lọc** (thanh bên trái, áp dụng cho mọi tab): phân khúc, khu vực, khoảng năm review.

| Tab | Nội dung |
|---|---|
| **Tổng quan** | 5 chỉ số KPI. Điểm ròng theo khía cạnh. Phân bố 5 mức cảm xúc. Xu hướng điểm ròng theo năm (chọn được khía cạnh hiển thị). |
| **Phân khúc & khu vực** | Heatmap điểm ròng: phân khúc × khía cạnh và khu vực × khía cạnh. Biểu đồ phân tán điểm Google so với điểm cảm xúc trong review, kèm hệ số tương quan. |
| **Cơ sở lưu trú** | **Tìm theo tên** (gõ có dấu hay không dấu đều được, ví dụ "hoang gia"). **Tìm cơ sở phù hợp:** chọn các khía cạnh bạn quan tâm, số lượt nhắc tối thiểu và điểm Google tối thiểu → bảng xếp hạng theo *điểm phù hợp* (đã hiệu chỉnh theo số lượt nhắc), kèm điểm từng khía cạnh, khía cạnh mạnh nhất và yếu nhất. Bấm vào một dòng để mở hồ sơ. **Hồ sơ cơ sở:** chỉ số chính, hạng trong phân khúc; *nhận định tự động* (điểm mạnh và điểm yếu so với trung bình phân khúc, khía cạnh bị chê nhiều nhất, xu hướng 12 tháng, chênh lệch giữa điểm Google và cảm xúc, review dồn vào một quý); bản đồ vị trí và 5 đối thủ gần nhất cùng phân khúc; biểu đồ so với trung bình phân khúc; diễn biến theo năm hoặc theo quý; bảng so sánh với đối thủ; các câu khách khen và chê, lọc theo khía cạnh. |
| **So sánh cơ sở** | Chọn 2–3 cơ sở (tìm nhanh không dấu). Hiển thị: thẻ chỉ số từng nơi; *kết luận nhanh* (mỗi nơi dẫn đầu khía cạnh nào, nơi có điểm ròng cao nhất, cảnh báo ít dữ liệu hoặc review dồn vào một quý); biểu đồ cột nhóm và bảng điểm ròng theo 8 khía cạnh (in đậm ô cao nhất, kèm số lượt nhắc); điểm ròng theo năm; câu khen và chê của từng nơi đặt cạnh nhau, lọc theo cùng một khía cạnh. |
| **Trích dẫn review** | Tìm vế câu theo khía cạnh, nhãn cảm xúc và từ khóa, ví dụ "ồn" hoặc "bữa sáng". |

Tab **Tổng quan** và **Phân khúc & khu vực** đang ẩn; đặt `HIEN_TONG_QUAN = True` trong `dashboard/app.py` để hiện lại.

## 4. Chỉ số

- **Điểm ròng** = % lượt nhắc tích cực − % lượt nhắc tiêu cực, chạy từ −100% đến +100%. Đây là chỉ số chính.
- **Điểm cảm xúc TB**: trung bình theo thang −2 (rất tiêu cực) … +2 (rất tích cực).
- **Điểm TB có trọng số**: tính theo trọng số chọn mẫu phân tầng (`trong_so`), dùng để ước lượng cho toàn thành phố.
- Ô hoặc cơ sở có **dưới 5 lượt nhắc** được để trống hoặc ẩn đi, vì quá ít dữ liệu để kết luận.
- **Điểm phù hợp** (tab Cơ sở lưu trú) = trung bình các khía cạnh đã chọn của điểm ròng hiệu chỉnh (n·điểm ròng + 5·TB thành phố) / (n + 5). Cách này kéo điểm của cơ sở ít lượt nhắc về mức trung bình, nên 3/3 lượt khen không xếp trên 90/100.

## 5. Lưu ý diễn giải

- **69% nhãn là dự đoán của PhoBERT tinh chỉnh.** Trên bộ test, mô hình đạt macro-F1 0,72 và accuracy 0,85. Phần còn lại là nhãn gán tay.
- **Khía cạnh do từ điển gán:** khoảng 11% cặp bị gán nhầm khía cạnh.
- **Số review hiển thị** chỉ tính các review có ít nhất một lượt nhắc khía cạnh (3.784 trên tổng 4.525 review).
- **Số cơ sở:** 140 trên 142 cơ sở có lượt nhắc khía cạnh.
