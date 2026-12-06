# Hướng dẫn gán nhãn cảm xúc theo cặp (vế, khía cạnh) – thang 5 mức

## 1. Mục đích
Tạo **bộ dữ liệu gán tay** cho 3 việc:
- **train** (huấn luyện): dạy phương pháp có học (vd tinh chỉnh mô hình ngôn ngữ).
- **dev** (phát triển): tinh chỉnh hướng dẫn này và cấu hình phương pháp (ngưỡng, prompt, từ điển…).
- **test** (kiểm tra): đánh giá khách quan, **chỉ dùng một lần** để so sánh các phương pháp.

Vì vậy:
- **Bộ dev và bộ train được gán sẵn bằng LLM (Claude), người gán duyệt lại.** Hai bộ này dùng để tinh chỉnh hướng dẫn, từ điển và huấn luyện mô hình, không dùng để báo cáo kết quả cuối, nên chấp nhận nhãn gợi ý để tiết kiệm công. Quy trình duyệt:
  - **Bộ dev (~580 cặp): duyệt toàn bộ.** Đọc từng cặp, giữ hoặc sửa `nhan_cam_xuc` và `khia_canh_thieu` theo hướng dẫn này. Lý do LLM chọn nhãn nằm ở cột `ghi_chu`.
  - **Bộ train (~3.170 cặp): duyệt tối thiểu các dòng có `ghi_chu`** (ca phân vân, mức "Rất", "Sai khía cạnh") **và một mẫu ngẫu nhiên khoảng 300 dòng còn lại**. Tỷ lệ phải sửa trên mẫu ngẫu nhiên là ước lượng tỷ lệ lỗi của nhãn train; nếu > 10% thì nên duyệt toàn bộ.
  - Duyệt xong dòng nào thì đổi `nguon_nhan` từ "Claude – chưa duyệt" thành **"Claude – đã duyệt"** (giữ nguyên nhãn) hoặc **"Người gán – đã sửa"** (có sửa nhãn).
  - Tỷ lệ dòng phải sửa được ghi lại và nêu trong báo cáo, như một thước đo độ tin cậy của nhãn gợi ý.
  - **Lưu ý khi báo cáo:** mô hình học trên bộ train do LLM gán sẽ học theo cách gán nhãn của LLM (*silver labels*). Nếu một trong các phương pháp được so sánh cũng dùng LLM, cần nêu rõ điều này như một hạn chế.
- **Bộ test: nguyên tắc là không dùng mô hình, LLM hay công cụ tự động** để gán hoặc gợi ý nhãn. Nếu nhãn test do máy gợi ý, kết quả đánh giá (nhất là của phương pháp dựa trên LLM) sẽ tốt hơn thực tế.
  - **Hiện trạng (2026-12-06):** bộ test được LLM gán sẵn rồi **người gán duyệt toàn bộ** (100 dòng ưu tiên duyệt kỹ, 26 dòng sửa; phần còn lại người duyệt chấp nhận nhãn). Bản trước khi gán và trước khi review lưu ở `backup/`. **Hạn chế cần nêu trong báo cáo:** nhãn test là nhãn LLM đã người duyệt, không phải gán tay từ đầu, nên có thể nghiêng theo cách gán của LLM (cùng nguồn với train).
- Kết quả trên bộ dev **không** được dùng để so sánh các phương pháp – chỉ bộ test (người gán hoàn toàn) mới dùng cho mục đích đó.
- Gán **độc lập**: không xem kết quả của phương pháp tự động, không bàn nhãn với người gán thứ hai trước khi xong.

## 2. Đơn vị gán nhãn: cặp (vế, khía cạnh)
Mỗi dòng là **một cặp**: một **vế** (một ý tách ra từ review) và **một khía cạnh** mà từ điển cho là vế đó nhắc tới.
- Vế nhắc tới 2 khía cạnh thì có **2 dòng**, gán **riêng** cho từng khía cạnh. Ví dụ vế "phòng rộng nhưng hơi bẩn" (nếu chưa tách được):
  - (vế, **Phòng**) → Tích cực (phòng rộng)
  - (vế, **Vệ sinh**) → Tiêu cực (hơi bẩn)
- Câu hỏi khi gán: **"Vế này đánh giá khía cạnh [X] như thế nào?"** Chỉ xét phần nói về khía cạnh X, bỏ qua phần nói về khía cạnh khác.
- Cột **Ngữ cảnh** hiện cả review, vế đang gán được đánh dấu bằng 【 】. Chỉ đọc ngữ cảnh để hiểu nghĩa (ví dụ vế "sạch sẽ" đứng sau "phòng"), **không** suy ra từ giọng chung của cả review.
- File không hiện số sao và tên khách sạn, để nhãn không bị ảnh hưởng.

## 3. Nhãn cảm xúc (cột `nhan_cam_xuc`)

### 3.1 Năm mức cảm xúc

| Nhãn | Điểm | Khi nào | Ví dụ (khía cạnh đang xét) |
|---|:-:|---|---|
| **Rất tích cực** | +2 | Khen **mạnh**: có từ nhấn mạnh (*rất, cực kỳ, siêu, quá, vô cùng*), từ mức cao nhất (*tuyệt vời, xuất sắc, hoàn hảo, nhất Đà Nẵng, 10 điểm*), hoặc khen kèm cảm xúc rõ (*rất hài lòng, mê luôn, thích cực*) | "nhân viên **siêu** nhiệt tình" (Nhân viên) · "view **tuyệt đẹp**" (Phòng) · "sạch **không một hạt bụi**" (Vệ sinh) · "giá **quá** rẻ so với chất lượng" (Giá cả) |
| **Tích cực** | +1 | Khen, hài lòng, nêu ưu điểm **ở mức thường**, không nhấn mạnh | "nhân viên nhiệt tình" · "phòng sạch sẽ" · "gần biển" · "giá hợp lý" · "phòng ổn" · "đồ ăn ngon" |
| **Trung tính** | 0 | Chỉ kể sự việc, mô tả, không đánh giá; đánh giá mức "tạm", "bình thường"; hoặc góp ý, đề xuất cải thiện | "giá 250k" · "phòng ở tầng 3" · "có hồ bơi" · "phòng tạm ổn" · "đồ ăn bình thường" |
| **Tiêu cực** | −1 | Chê, phàn nàn **ở mức thường hoặc nhẹ**; thiếu sót nhỏ | "phòng **hơi** nhỏ" · "giá hơi mắc" · "wifi yếu" · "nhân viên chưa nhiệt tình lắm" |
| **Rất tiêu cực** | −2 | Chê **mạnh**: có từ nhấn mạnh (*rất, quá, cực kỳ, kinh khủng, tệ hại*), sự cố nghiêm trọng (côn trùng, rệp, mất đồ, mất an toàn, không có nước/điện, bị đuổi, bị lừa), cảm xúc mạnh (*bức xúc, ghê, thất vọng tràn trề*), hoặc cảnh báo người khác | "phòng **bẩn kinh khủng**" · "**gián** bò khắp giường" · "nhân viên **chửi** khách" · "**lừa đảo**, giá khác hoàn toàn lúc đặt" · "mọi người **đừng** đặt" |

### 3.2 Hai nhãn đặc biệt

| Nhãn | Khi nào | Ví dụ |
|---|---|---|
| **Sai khía cạnh** | Vế **không** nói về khía cạnh ở cột `khia_canh` (từ điển gán nhầm) | ("nhân viên ăn nói lịch sự", **Ăn uống**) – "ăn nói" không phải đồ ăn · ("biển hiệu khó nhìn", **Vị trí**) · ("chủ yếu khách Tây", **Nhân viên/Dịch vụ**) |
| **Bỏ qua** | Vế vô nghĩa, bị cắt cụt, không nói về cơ sở lưu trú, hoặc viết bằng ngôn ngữ khác | "QUAN" · "due to a busy schedule" · "trời mưa cả tuần" |

> Phân biệt: **Sai khía cạnh** = vế có nghĩa nhưng không thuộc khía cạnh đang xét. **Bỏ qua** = cả vế không dùng được, dù xét khía cạnh nào.

### 3.3 Cách chọn mức – quy ước thống nhất
1. **Ba bước:** (a) vế có nói về khía cạnh X không? Không → *Sai khía cạnh*. (b) Khen, chê hay không đánh giá? → chọn phía. (c) Chỉ khi có **dấu hiệu nhấn mạnh rõ ràng** ở mục 3.1 mới lên mức "Rất".
2. **Phân vân giữa mức thường và mức "Rất"** → chọn **mức thường** (Tích cực / Tiêu cực) và ghi lý do vào `ghi_chu`. Mức "Rất" phải có căn cứ trên chữ.
3. **Mức độ từ:**
   - "ổn", "ok", "được", "khá tốt", "tốt" → **Tích cực**.
   - "tạm", "tạm được", "tạm ổn", "bình thường", "cũng được" → **Trung tính**.
   - "rất tốt", "quá đẹp", "tuyệt vời", "xuất sắc", "hoàn hảo" → **Rất tích cực**.
   - "hơi", "chưa … lắm", "hơi bị", "không được tốt lắm" → **Tiêu cực**.
   - "rất tệ", "quá tệ", "kinh khủng", "tệ hại", "không thể chấp nhận" → **Rất tiêu cực**.
4. **Từ nhấn mạnh đứng một mình chưa đủ:** "rất bình thường" vẫn là **Trung tính**; "rất ok" là **Rất tích cực**.
5. **Có / không có tiện ích:**
   - Nêu có tiện ích, không đánh giá ("có hồ bơi") → **Trung tính**.
   - Có kèm từ đánh giá ("có hồ bơi rộng, đẹp") → **Tích cực**.
   - Thiếu thứ đáng lẽ phải có ("không có nước nóng") → **Tiêu cực**; thiếu thứ **thiết yếu** làm hỏng kỳ ở ("cả đêm không có nước", "mất điện không ai xử lý") → **Rất tiêu cực**.
6. **Phủ định:** đọc cả cụm. "không sạch" → Tiêu cực. "không ồn", "không có gì để chê" → Tích cực. "không chê vào đâu được" → Rất tích cực.
7. **Gợi ý, mong muốn, góp ý:** "nên thay ga giường mới", "mong cải thiện wifi", "nếu có thêm quạt thì tốt hơn" → **Trung tính** (chỉ là đề xuất, không trực tiếp chê). Nếu vế **có lời chê rõ** đi kèm ("nền không sạch lắm, mong chủ để ý") thì gán theo lời chê (**Tiêu cực**). "mong có dịp quay lại" → **Tích cực** (thường là khía cạnh Chung, không xuất hiện trong file).
8. **So sánh, kỳ vọng:** "không giống hình", "không đáng tiền" → Tiêu cực; "khác xa hình, như bị lừa" → Rất tiêu cực. "đẹp hơn hình", "đáng đồng tiền" → Tích cực; "đáng từng đồng" → Rất tích cực.
9. **Một vế vừa khen vừa chê cùng một khía cạnh** ("phòng đẹp nhưng nhỏ" chưa tách được, khía cạnh Phòng): chọn theo **ý được nhấn mạnh hơn**. Không phân biệt được thì chọn **Tiêu cực** (với người chọn khách sạn, điểm trừ quan trọng hơn) và ghi "lẫn" ở `ghi_chu`. Không dùng Trung tính cho trường hợp này.
10. **Kể chuyện có hàm ý:** "vào 2 tiếng phải bỏ phòng đi chỗ khác" → **Rất tiêu cực** (sự cố khiến phải bỏ đi). "nhân viên chở ra sân bay lúc 4h sáng" → **Tích cực**, hoặc **Rất tích cực** nếu có lời khen kèm theo.
11. **Mỉa mai:** "sạch quá cơ, toàn tóc" → **Rất tiêu cực** (mỉa mai thường mang cảm xúc mạnh); nếu nhẹ nhàng ("phòng 'rộng' lắm, quay người là chạm tường") → **Tiêu cực**.
12. **Emoji và dấu câu** được tính như từ ngữ: 😍👍 tích cực, 😡👎 tiêu cực. Nhiều emoji hoặc "!!!" cùng chiều với lời khen/chê có thể nâng lên mức "Rất". Emoji **một mình** không đủ để nâng mức.
13. **Đề nghị người khác:** "mọi người nên ở" → Tích cực; "nhất định phải ở", "recommend 100%" → Rất tích cực; "mọi người cân nhắc" → Tiêu cực; "tránh xa", "đừng đặt" → Rất tiêu cực.
14. **Phân vân giữa hai nhãn bất kỳ:** chọn nhãn hợp lý hơn, ghi lý do ngắn vào `ghi_chu`. **Không để trống** `nhan_cam_xuc`.

## 4. Khía cạnh

### 4.1 Cột `khia_canh` – khía cạnh đang xét
Do **từ điển tự động** gán (notebook 04). Không sửa cột này. Nếu từ điển gán nhầm → chọn nhãn **Sai khía cạnh**.

### 4.2 Cột `khia_canh_thieu` – khía cạnh bị bỏ sót
Nếu vế còn nói về khía cạnh **khác** mà **không có dòng** trong file, ghi tên khía cạnh đó vào `khia_canh_thieu` (nhiều khía cạnh cách nhau bằng `|`, ví dụ `Vệ sinh|Giá cả`). Chỉ cần ghi ở **một** dòng của vế. Cột này dùng để đo độ đầy đủ của từ điển; **không** cần gán cảm xúc cho khía cạnh bị thiếu.

### 4.3 Danh sách 8 khía cạnh

| Khía cạnh | Bao gồm |
|---|---|
| **Phòng** | căn phòng, giường, chăn ga, view từ phòng (kể cả view biển), nhà tắm/toilet, điều hòa, quạt, nước nóng, thiết bị, độ rộng, độ ồn/yên tĩnh, nội thất, thiết kế, độ thoáng/mát, giấc ngủ |
| **Vệ sinh** | độ sạch, mùi, côn trùng, dọn dẹp, gọn gàng |
| **Nhân viên/Dịch vụ** | thái độ nhân viên/chủ nhà, lễ tân, hỗ trợ, tư vấn, check-in/out, đặt phòng |
| **Vị trí** | khoảng cách tới biển/trung tâm/sân bay, đường đi, dễ tìm, đi lại/di chuyển, khu vực xung quanh, hàng quán gần đó |
| **Giá cả** | giá phòng, phụ phí, đáng tiền hay không |
| **Ăn uống** | bữa sáng, nhà hàng, đồ ăn, đồ uống của cơ sở |
| **Tiện ích** | hồ bơi, wifi, thang máy, chỗ để xe, đưa đón, thuê xe, giặt ủi, spa, gym, khu vui chơi |
| **Không gian/Cảnh quan** | không gian chung của cơ sở, khuôn viên, sân vườn, cây xanh, cảnh quan/phong cảnh, thiên nhiên, suối, kiến trúc |

Vế chỉ khen/chê tổng thể ("tuyệt vời", "sẽ quay lại") là khía cạnh **Chung**, **không** có trong file gán nhãn.

## 5. Quy trình
1. **Duyệt bộ dev** (đã có nhãn gợi ý của LLM, xem mục 1) trước. Gặp ca khó thì ghi chú.
2. **Rà soát** các ca có ghi chú. Nếu cần quy ước mới thì **bổ sung vào mục 3.3** của hướng dẫn này, kèm ngày sửa.
3. **Chốt hướng dẫn**, rồi **duyệt bộ train** (nhãn gợi ý của LLM) và **gán tay bộ test**. Trong lúc gán test **không sửa hướng dẫn**.
4. **Người thứ hai** gán độc lập file `test_overlap_annotator2.xlsx` (một phần của bộ test). Đo đồng thuận bằng:
   - **Cohen's kappa có trọng số (bậc hai)** trên 5 mức: thang có thứ tự, nên lệch "Tích cực" ↔ "Rất tích cực" bị phạt nhẹ hơn lệch "Tích cực" ↔ "Tiêu cực".
   - **Cohen's kappa thường** sau khi gộp về 3 mức (tích cực / trung tính / tiêu cực), để so với các nghiên cứu dùng 3 mức.
   - κ ≥ 0,6 là chấp nhận được, κ ≥ 0,8 là rất tốt (Landis & Koch, 1977). Nếu κ thấp, xem các cặp bất đồng để làm rõ hướng dẫn. Các cặp có nhãn **Sai khía cạnh** hoặc **Bỏ qua** ở một trong hai người được tính riêng (tỷ lệ đồng ý), không đưa vào kappa 5 mức.
5. Thời gian ước tính: khoảng 6–10 giây/cặp (thang 5 mức cần cân nhắc hơn thang 3 mức), tức khoảng 2–3 giờ cho 1.000 cặp. Nên chia thành nhiều phiên 30–45 phút để tránh mệt mỏi làm giảm chất lượng nhãn.

## 6. Kỹ thuật
- Mở file bằng Excel hoặc Google Sheets. Cột `nhan_cam_xuc` có danh sách chọn.
- **Không** sửa, xóa hay sắp xếp lại các cột `pair_id`, `ve`, `khia_canh`. Notebook ghép nhãn theo `pair_id` và kiểm tra lại bằng nội dung vế.
- Lưu đúng tên file, định dạng `.xlsx`.

## Lịch sử sửa đổi
- 2026-12-06: duyệt bộ train theo mẫu: 506 dòng có ghi chú/ưu tiên + 300 dòng ngẫu nhiên (5 dòng sửa nhãn); các dòng còn lại vẫn là nhãn LLM chưa duyệt.
- 2026-12-06: người gán duyệt xong bộ dev (6 dòng sửa) và bộ test (26 dòng sửa).
- 2026-12-06 (sau review bộ test): **góp ý/đề xuất cải thiện → Trung tính** (trước là Tiêu cực), áp dụng lại cho test, dev, train. Tiếng ồn/cách âm vẫn thuộc **Phòng**.
- 2026-12-06: bộ test được gán sẵn bằng LLM theo yêu cầu (chưa duyệt) – xem lưu ý ở mục 1; cần duyệt toàn bộ trước khi báo cáo.
- 2026-11-28: bộ train cũng được gán sẵn bằng LLM (duyệt các dòng có ghi chú và một mẫu ngẫu nhiên); bộ test vẫn gán tay hoàn toàn.
- 2026-11-28: bộ dev được gán sẵn bằng LLM và bắt buộc người duyệt; bộ train và test vẫn gán tay hoàn toàn. Sửa từ điển khía cạnh theo lỗi "Sai khía cạnh" phát hiện trên bộ dev (notebook 04, lần sửa 3).
- 2026-11-28: thêm khía cạnh thứ 8 **Không gian/Cảnh quan** (kiểm chứng bằng tần suất từ, notebook 04 mục 5); "view biển" tính là Phòng, không phải Vị trí.
- 2026-11-28: chuyển sang thang **5 mức**, gán theo **cặp (vế, khía cạnh)**, thêm nhãn **Sai khía cạnh**, cột `khia_canh_thieu` thay cho `khia_canh_dung`, thêm bộ **train**. Nhãn 3 mức cũ của bộ dev được lưu ở `backup/`, không chuyển sang (khác thang đo).
