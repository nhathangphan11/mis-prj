# Hướng dẫn gán nhãn cảm xúc theo vế

## 1. Mục đích
Tạo **bộ dữ liệu chuẩn (gán tay)** để đánh giá khách quan hai phương pháp gán cảm xúc tự động. Vì vậy:
- **Không dùng mô hình, LLM hay công cụ tự động** để gán hoặc gợi ý nhãn cho bộ kiểm tra (test).
- Gán **độc lập**: không xem kết quả của phương pháp tự động, không bàn nhãn với người gán thứ hai trước khi xong.

## 2. Đơn vị gán nhãn
Mỗi dòng là **một vế** (một ý) tách ra từ review. Cột **Ngữ cảnh** hiện cả review, vế đang gán được đánh dấu bằng 【 】.
- Gán cảm xúc **của chính vế đó**. Chỉ đọc ngữ cảnh để hiểu nghĩa (ví dụ vế "sạch sẽ" đứng sau "phòng"), **không** suy ra từ giọng chung của cả review.
- File không hiện số sao của review, để nhãn không bị ảnh hưởng bởi số sao.

## 3. Nhãn cảm xúc (cột `nhan_cam_xuc`)

| Nhãn | Khi nào | Ví dụ |
|---|---|---|
| **Tích cực** | Khen, hài lòng, nêu ưu điểm, khuyên nên ở | "nhân viên nhiệt tình" · "giá hợp lý" · "rất gần biển mỹ khê" · "phòng ổn" · "decor cũng rất đẹp" |
| **Tiêu cực** | Chê, phàn nàn, thất vọng, thiếu thứ cơ bản, đề nghị sửa chữa (ngụ ý đang chưa tốt), mỉa mai | "giá mắc" · "bụi phủ kín từ tủ đến sàn" · "bồn cầu không có nước" · "thang máy xuống cấp cần sửa chữa" · "sạch quá cơ, toàn tóc" |
| **Trung tính** | Chỉ kể sự việc hoặc mô tả, không đánh giá; mức đánh giá "tạm", "bình thường" | "Giá 250k" · "mình đặt phòng trên agoda" · "phòng ở tầng 3" · "tạm ổn" · "bình thường" |
| **Bỏ qua** | Vế vô nghĩa hoặc bị cắt cụt, không nói về cơ sở lưu trú (thời tiết, quảng cáo…), viết bằng ngôn ngữ khác | "QUAN" · "due to a busy schedule" · "trời mưa cả tuần" |

### Các trường hợp khó – quy ước thống nhất
1. **Mức độ:** "ổn", "ok", "được", "khá tốt" → **Tích cực**. "tạm", "tạm được", "tạm ổn", "bình thường", "cũng được" → **Trung tính**.
2. **Có / không có tiện ích:**
   - Nêu có tiện ích mà không đánh giá ("có hồ bơi") → **Trung tính**.
   - Có kèm từ đánh giá ("có hồ bơi rộng, đẹp") → **Tích cực**.
   - Thiếu thứ đáng lẽ phải có ("không có nước nóng", "không có wifi") → **Tiêu cực**.
3. **Phủ định:** đọc cả cụm. "không sạch" → Tiêu cực. "không ồn" hoặc "không có gì để chê" → Tích cực.
4. **Gợi ý, mong muốn:** "nên thay ga giường mới", "mong khách sạn cải thiện wifi" → **Tiêu cực** (ngụ ý hiện tại chưa tốt). "mong có dịp quay lại" → **Tích cực**.
5. **So sánh, kỳ vọng:** "không giống hình", "không đáng tiền" → Tiêu cực. "đẹp hơn hình", "đáng đồng tiền" → Tích cực.
6. **Một vế vừa khen vừa chê** (chưa tách được): chọn theo **ý được nhấn mạnh hơn**. Nếu không phân biệt được thì chọn **Tiêu cực** (với người chọn khách sạn, điểm trừ quan trọng hơn) và ghi "lẫn" ở cột ghi chú.
7. **Kể chuyện có hàm ý:** "mình vào 2 tiếng phải bỏ phòng đi chỗ khác" → **Tiêu cực**, vì hàm ý rất rõ dù không có từ chê.
8. **Emoji** được tính như từ ngữ: 😍👍 tích cực, 😡👎 tiêu cực.
9. **Phân vân** giữa hai nhãn: chọn nhãn hợp lý hơn và ghi lý do ngắn vào ghi chú. Không để trống.

## 4. Khía cạnh (cột `khia_canh_dung`)
Cột `khia_canh_tu_dien` là khía cạnh do **từ điển tự động** gán.
- **Đúng và đủ** → để trống `khia_canh_dung`.
- **Sai hoặc thiếu** → ghi đầy đủ các khía cạnh đúng, cách nhau bằng `|`, ví dụ `Phòng|Vệ sinh`.
- Vế không nói về khía cạnh cụ thể nào → ghi `Chung`.

Danh sách khía cạnh: **Phòng · Vệ sinh · Nhân viên/Dịch vụ · Vị trí · Giá cả · Ăn uống · Tiện ích · Chung**.

| Khía cạnh | Bao gồm |
|---|---|
| Phòng | căn phòng, giường, chăn ga, view, nhà tắm/toilet, điều hòa, độ rộng, độ ồn/yên tĩnh, nội thất |
| Vệ sinh | độ sạch, mùi, côn trùng, dọn dẹp |
| Nhân viên/Dịch vụ | thái độ nhân viên/chủ nhà, lễ tân, hỗ trợ, check-in/out, đặt phòng |
| Vị trí | khoảng cách tới biển/trung tâm/sân bay, đường đi, khu vực xung quanh |
| Giá cả | giá phòng, phụ phí, đáng tiền hay không |
| Ăn uống | bữa sáng, nhà hàng, đồ ăn, đồ uống |
| Tiện ích | hồ bơi, wifi, thang máy, chỗ để xe, đưa đón, giặt ủi, spa, khuôn viên |

Cột này dùng để **đo độ chính xác của từ điển**. Không cần quá kỹ, nhưng đã thấy sai thì ghi lại.

## 5. Quy trình
1. **Gán bộ phát triển (dev)** trước. Gặp ca khó thì ghi chú.
2. **Rà soát** các ca có ghi chú. Nếu cần quy ước mới thì **bổ sung vào mục 3** của hướng dẫn này, kèm ngày sửa.
3. **Chốt hướng dẫn**, rồi mới gán **bộ kiểm tra (test)**. Trong lúc gán test **không sửa hướng dẫn**.
4. **Người thứ hai** gán độc lập file `test_overlap_annotator2.xlsx` (một phần của bộ test). Hai bộ nhãn dùng để tính **Cohen's kappa**, đo mức đồng thuận giữa hai người:
   - κ ≥ 0,6 là chấp nhận được, κ ≥ 0,8 là rất tốt (Landis & Koch, 1977).
   - Nếu κ thấp, xem các vế bất đồng để làm rõ hướng dẫn.
5. Thời gian ước tính: khoảng 5–8 giây/vế, tức khoảng 1,5–2 giờ cho 1.000 vế. Nên chia thành nhiều phiên 30–45 phút để tránh mệt mỏi làm giảm chất lượng nhãn.

## 6. Kỹ thuật
- Mở file bằng Excel hoặc Google Sheets. Cột `nhan_cam_xuc` có danh sách chọn.
- **Không** sửa, xóa hay sắp xếp lại các cột `clause_id`, `ve`. Notebook ghép nhãn theo `clause_id` và kiểm tra lại bằng nội dung vế.
- Lưu đúng tên file, định dạng `.xlsx`.
