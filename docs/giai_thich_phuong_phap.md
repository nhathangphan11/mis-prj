# Giải thích các phương pháp, công thức, mô hình dùng trong đồ án

Mỗi mục gồm: **Là gì** · **Cơ chế** · **Dùng làm gì trong đề tài** · **Nếu cô hỏi** (câu trả lời gợi ý).
Số liệu lấy từ kết quả notebook ngày 15/11/2026.

---

## 0. Khái niệm nền

### p-value (giá trị p) trong kiểm định giả thuyết
- **Là gì:** xác suất thu được kết quả khác biệt ít nhất như quan sát được, **nếu giả thuyết "không có khác biệt" (H₀) là đúng**.
- **Cơ chế:** p nhỏ (thường < 0,05) nghĩa là khác biệt khó xảy ra do ngẫu nhiên, nên bác bỏ H₀. p lớn nghĩa là **chưa có bằng chứng** khác biệt; điều này không chứng minh hai nhóm giống hệt nhau.
- **Dùng trong đề tài:** kiểm định KS, Kruskal–Wallis, McNemar.
- **Nếu cô hỏi "p = 0,91 nghĩa là gì?":** Nếu mẫu thật sự giống khung mẫu, thì khả năng thấy mức chênh lệch như hiện tại là 91%, tức là chênh lệch rất nhỏ, hoàn toàn do ngẫu nhiên. Vì vậy không có bằng chứng mẫu bị lệch.

### Trung bình, trung vị, độ lệch chuẩn
- **Trung vị** là giá trị đứng giữa khi xếp dữ liệu theo thứ tự. Đề tài dùng trung vị cho số review vì phân bố **lệch phải mạnh**: đa số cơ sở có vài chục review, vài resort có hàng nghìn. Khi đó trung bình bị các giá trị cực lớn kéo lên, không đại diện cho "cơ sở điển hình".
- **Độ lệch chuẩn (SD)** đo mức phân tán quanh trung bình. SD điểm sao ≈ 1,24 nghĩa là điểm của từng review thường cách điểm trung bình của cơ sở khoảng 1,2 sao.
- **Thang log** trên biểu đồ số review: mỗi vạch gấp 10 lần vạch trước, giúp nhìn được cả cơ sở 5 review lẫn cơ sở 10.000 review trên cùng một hình.

---

## 1. Thu thập và làm sạch danh sách cơ sở

### Chuẩn hóa Unicode NFC
- **Là gì:** quy chuẩn của Unicode (UAX #15) đưa mọi chữ có dấu về **một cách mã hóa duy nhất**.
- **Cơ chế:** chữ "ở" có thể lưu thành 1 ký tự dựng sẵn, hoặc thành "o" cộng các dấu tổ hợp riêng. Hai cách hiển thị giống nhau nhưng máy so sánh là khác nhau. NFC gộp tất cả về dạng dựng sẵn.
- **Dùng trong đề tài:** chuẩn hóa tên cơ sở, loại hình, phường, nội dung review **trước khi so sánh**. Nếu không, phép lọc "Nhà ở" hay so tên phường sẽ bỏ sót.
- **Nếu cô hỏi "sao phải làm?":** Dữ liệu Google có cả hai cách mã hóa. Notebook đã đếm số giá trị thực sự bị thay đổi khi chuẩn hóa, cho thấy đây là vấn đề thật chứ không phải lý thuyết.

### Xác định "Đà Nẵng cũ": tên phường + khung tọa độ
- **Cơ chế:** sau sáp nhập ngày 1/7/2025, địa chỉ nào cũng ghi "Đà Nẵng", nên lọc theo **tên phường/xã mới** (14 phường, 2 xã, đặc khu Hoàng Sa thuộc Đà Nẵng cũ). Dòng không có tên phường thì xét **khung tọa độ** (vĩ độ 15,94–16,22; kinh độ 107,82–108,36). Dòng có tên phường nhưng tọa độ nằm ngoài khung bị coi là địa chỉ mâu thuẫn và bị loại.
- **Căn cứ khung tọa độ:** lấy từ chính dữ liệu, cụ thể là phạm vi tọa độ của các cơ sở ghi rõ phường thuộc Đà Nẵng cũ.
- **Nếu cô hỏi "sao không dùng tọa độ luôn?":** Khung chữ nhật lấn sang vài phường giáp ranh như Điện Bàn Đông, Chân Mây – Lăng Cô. Vì vậy tên phường là tiêu chí chính, tọa độ chỉ để bổ sung và kiểm tra chéo.

### Nhận diện tin đăng theo loại phòng (quy tắc / biểu thức chính quy)
- **Là gì:** quy tắc dựa trên mẫu chữ (regex) để phát hiện "địa điểm" thực chất là một loại phòng, ví dụ "Homie Hava Homestay - Double Room…".
- **Cơ chế:** xét phần tên sau dấu " - " cuối cùng. Coi là tin theo loại phòng khi phần đó có từ chỉ loại phòng tiếng Anh (room, villa, suite…), **đồng thời** không có tên loại hình (homestay, hotel…) và không có chữ tiếng Việt có dấu.
- **Dùng để:** tránh đếm một cơ sở thành nhiều cơ sở. Đã bỏ 85 tin.

### Danh sách trắng loại hình (whitelist) và gán phân khúc
- **Cơ chế:** liệt kê những loại hình **là** lưu trú, thay vì liệt kê những loại hình cần loại, vì Google có hàng nghìn loại hình nên danh sách loại trừ dễ sót. Phân khúc xét **tên cơ sở trước**, sau đó mới tới nhãn Google, vì 35% nhãn Google không khớp với tên (ví dụ "Sheraton … Resort" bị Google ghi là "Khách sạn").
- **Nếu cô hỏi về "Nhà nghỉ trượt tuyết":** Đây là bản dịch máy của "Lodge" (nhà nghỉ), không liên quan đến trượt tuyết.

### Láng giềng gần nhất (Nearest Neighbor) để gán khu vực
- **Là gì:** gán cho một điểm nhãn của **điểm đã biết nhãn gần nó nhất**.
- **Cơ chế:** tính khoảng cách Euclid trên (vĩ độ, kinh độ) tới mọi cơ sở đã biết khu vực, rồi lấy khu vực của cơ sở gần nhất. Ở Đà Nẵng, 1° vĩ độ ≈ 111 km và 1° kinh độ ≈ 107 km, gần bằng nhau, nên dùng khoảng cách Euclid trực tiếp là đủ chính xác.
- **Dùng để:** gán khu vực cho 6 cơ sở không ghi tên phường, ví dụ Hyatt Regency được gán vào Ngũ Hành Sơn.

---

## 2. Khung mẫu và chọn mẫu

### Ngưỡng ≥ 30 review: sai số chuẩn và khoảng tin cậy
- **Công thức:**
  - Sai số chuẩn của điểm trung bình: **SE = SD / √n**
  - Khoảng tin cậy 95%: **điểm trung bình ± 1,96 × SE**
- **Cơ chế:** càng nhiều review thì điểm trung bình càng ổn định, và sai số giảm theo căn bậc hai của số review. SD = 1,24 được tính từ phân bố 1–5 sao thật của 329 cơ sở.
  - n = 30: ±1,96 × 1,24/√30 ≈ **±0,44 sao**
  - n = 10: ≈ ±0,77 sao
- **Định lý giới hạn trung tâm:** khi n đủ lớn (quy tắc kinh nghiệm là n ≥ 30), trung bình mẫu có phân phối xấp xỉ chuẩn, nên dùng được hệ số 1,96.
- **Căn cứ thứ hai:** 37,1% cơ sở có ≥ 30 review nhưng chiếm **98,3% tổng số review**, nên bỏ cơ sở nhỏ gần như không mất thông tin.
- **Nếu cô hỏi "sao không lấy 50?":** Đường sai số giảm chậm sau 30 (ví dụ n = 50 vẫn còn ±0,34), trong khi số cơ sở bị loại thêm nhiều, nên tăng ngưỡng được ít mà mất nhiều.

### Chọn mẫu ngẫu nhiên phân tầng (Stratified random sampling)
- **Là gì:** chia tổng thể thành các nhóm đồng nhất (**tầng**), rồi rút ngẫu nhiên **trong từng tầng**.
- **Cơ chế:** 5 phân khúc × 5 khu vực = 25 tầng. Trong mỗi tầng rút ngẫu nhiên với `random_state = 42` cố định, để chạy lại vẫn ra đúng mẫu đó.
- **Dùng để:**
  1. Bảo đảm mọi phân khúc và khu vực đều có mặt, để ô lọc nào trên dashboard cũng có dữ liệu.
  2. Giảm sai số so với rút ngẫu nhiên đơn giản, khi các tầng khác nhau rõ (Kruskal–Wallis đã chứng minh điều này).
- **Nguồn:** Cochran (1977), *Sampling Techniques*, chương 5.

### Công thức cỡ mẫu Cochran, có hiệu chỉnh tổng thể hữu hạn
- **Công thức:**
  - **n₀ = z² · p(1−p) / e²**
  - **n = n₀ / (1 + (n₀ − 1)/N)**
- **Ý nghĩa ký hiệu:**
  - z = 1,96 (độ tin cậy 95%).
  - p = 0,5 (chưa biết tỷ lệ thật; chọn 0,5 vì p(1−p) lớn nhất, nên cỡ mẫu "an toàn nhất").
  - e = sai số cho phép.
  - N = 333 cơ sở trong khung mẫu.
- **Cơ chế:** n₀ là cỡ mẫu cần nếu tổng thể vô hạn. Vế thứ hai là hiệu chỉnh khi tổng thể nhỏ: lấy mẫu chiếm phần lớn tổng thể thì thông tin đã gần đủ.
- **Kết quả:** e = 7% → n₀ = 196 → n = **124**. Mẫu thực tế 142 đạt sai số **±6,2%**, theo công thức e = 1,96·√(0,25/n · (N−n)/(N−1)).
- **Nếu cô hỏi "tỷ lệ gì?":** Ví dụ ước lượng "bao nhiêu % khách sạn Đà Nẵng bị chê về vệ sinh" thì sai số ước lượng khoảng ±6 điểm phần trăm.

### Phân bổ theo tỷ lệ có mức sàn, và trọng số thiết kế
- **Công thức phân bổ:** n_h = min(N_h, max(5, làm tròn(n × N_h / N)))
  - Tầng lớn lấy theo tỷ lệ.
  - Tầng nhỏ được nâng lên tối thiểu 5 cơ sở.
  - Tầng có ít hơn 5 cơ sở thì lấy hết (10/25 tầng thuộc trường hợp này).
- **Trọng số thiết kế:** **w = N_h / n_h**, nghĩa là mỗi cơ sở trong mẫu "đại diện" cho w cơ sở trong khung.
- **Vì sao cần trọng số:** mức sàn làm tầng nhỏ bị lấy dư so với tỷ lệ. Khi tính số liệu cho **toàn thị trường** thì nhân trọng số để đưa cơ cấu về đúng khung (đã kiểm tra: tổng trọng số = 333). Số liệu theo **từng khách sạn** trên dashboard thì không cần trọng số.
- **Vì sao sàn là 5:** lý thuyết cần tối thiểu 2 cơ sở/tầng để ước lượng phương sai. Chọn 5 để khi lọc một ô trên dashboard có vài lựa chọn so sánh, và một cơ sở bất thường không chi phối kết quả của cả ô.

### Thay thế cơ sở không lấy được dữ liệu
- **Cơ chế:** chọn ngẫu nhiên (seed 42) một cơ sở **cùng tầng**, thuộc khung mẫu và chưa có trong mẫu. Vì cùng tầng nên N_h, n_h và trọng số không đổi. Mọi lần thay thế được ghi vào nhật ký `replacements.csv`.

### K = 100 review mới nhất
- **Lý do:**
  1. Review mới phản ánh hiện trạng cơ sở.
  2. Giới hạn để vài resort lớn không chiếm hết dữ liệu: không giới hạn thì 10% cơ sở lớn nhất chiếm 76% số review; với K = 100 chỉ còn 14%.
  3. Trung vị chỉ 75 review/cơ sở, nên 61% cơ sở được lấy hết review.
  4. Chi phí = Σ min(reviewsCount, K) × 0,6 USD/1.000 ≈ 6,24 USD.

---

## 3. Kiểm định thống kê

### Kiểm định Kolmogorov–Smirnov hai mẫu (KS)
- **Là gì:** kiểm định phi tham số so sánh **hai phân phối**, không cần giả định phân phối chuẩn.
- **Cơ chế:** vẽ đường phân phối tích lũy của hai nhóm (tỷ lệ quan sát ≤ x). Thống kê **D = khoảng cách dọc lớn nhất** giữa hai đường. D nhỏ và p lớn nghĩa là hai phân phối giống nhau.
- **Kết quả:** điểm Google D = 0,054, p = 0,91; số review D = 0,052, p = 0,93. Mẫu không lệch so với khung về điểm và quy mô.
- **Hạn chế (nói nếu cô hỏi sâu):** mẫu là tập con của khung nên hai nhóm không hoàn toàn độc lập. Kiểm định ở đây dùng mang tính **mô tả, kiểm tra độ lệch**, không phải suy luận chặt chẽ.

### Kiểm định Kruskal–Wallis
- **Là gì:** phiên bản phi tham số của ANOVA một yếu tố. Nó kiểm tra xem **≥ 3 nhóm** có cùng phân phối (cùng trung vị) hay không.
- **Cơ chế:** xếp hạng toàn bộ giá trị từ nhỏ đến lớn, rồi so sánh hạng trung bình giữa các nhóm. Thống kê H xấp xỉ phân phối χ² với (số nhóm − 1) bậc tự do.
- **Vì sao không dùng ANOVA:** điểm sao bị chặn trong 1–5 và lệch, không có phân phối chuẩn.
- **Kết quả:** H = 128,2, p < 0,0001. Điểm khác nhau rõ giữa 5 phân khúc (homestay và resort cao, nhà nghỉ và khách sạn thấp, phân tán rộng), nên phân tầng theo phân khúc là cần thiết.

---

## 4. Xử lý văn bản

### Chuẩn hóa văn bản
- **Cơ chế (quy tắc + regex):**
  - đổi `<br>` thành xuống dòng;
  - rút gọn chữ kéo dài ("đẹpppp" → "đẹp");
  - thay từ viết tắt phổ biến (ko/k → không, nv → nhân viên, ks → khách sạn…). Danh sách lấy từ **tần suất thực tế** trong dữ liệu;
  - với "k": chỉ thay khi đứng riêng và **không đi sau số**, vì "500k" là 500 nghìn đồng.
- **Giữ song song** văn bản gốc (để trích dẫn) và văn bản đã chuẩn hóa (để phân tích).

### Tách vế (clause segmentation) dựa trên quy tắc
- **Là gì:** chia review thành các mệnh đề, mỗi mệnh đề thường chỉ nói một ý.
- **Cơ chế** (thứ tự: câu → đoạn → mảnh):
  1. Tách câu theo dấu . ! ? ; xuống dòng.
  2. Tách theo **từ nối tương phản** (nhưng, tuy nhiên, mặc dù…), vì đây là nơi cảm xúc đổi chiều.
  3. Tách theo dấu phẩy.
  4. Mảnh ≤ 4 từ, đứng sau dấu phẩy và không có khía cạnh riêng thì gộp vào vế trước. Ví dụ "phòng rộng, thoáng" giữ thành một vế.
- **Vì sao cần:** "Phòng đẹp nhưng nhân viên kém" mà gán một cảm xúc cho cả câu thì mất thông tin "chê nhân viên".

### Gán khía cạnh bằng từ điển (lexicon-based aspect extraction)
- **Là gì:** cách đơn giản nhất của bài toán **phân tích cảm xúc theo khía cạnh** (Aspect-Based Sentiment Analysis, ABSA): xác định vế nói về khía cạnh nào bằng danh sách từ khóa.
- **Cơ chế:**
  - 7 nhóm từ khóa; so khớp nguyên từ, không phân biệt hoa thường.
  - Một vế có thể thuộc nhiều khía cạnh.
  - **Cụm loại trừ** cho từ đa nghĩa: "đặt phòng" không thuộc khía cạnh Phòng, "ngủ ngon" không thuộc Ăn uống, "chủ yếu" không phải "chủ nhà".
  - Không khớp từ nào thì xếp vào "Chung".
- **Ưu điểm:** minh bạch, giải thích được, không cần dữ liệu gán nhãn.
- **Nhược điểm:** sót cách diễn đạt lạ và nhầm từ đa nghĩa. Vì vậy độ chính xác của từ điển được **đo lại trên bộ gán nhãn tay** (cột "khía cạnh đúng").
- **Kết quả:** 17.579 vế; 83,4% review có ít nhất 1 khía cạnh.

---

## 5. Gán nhãn và đánh giá

### Bộ phát triển (dev) và bộ kiểm tra (test); rò rỉ dữ liệu
- **Dev (463 vế):** dùng để chốt hướng dẫn và tinh chỉnh phương pháp (ngưỡng, prompt).
- **Test (999 vế):** chỉ dùng **một lần** để so sánh cuối cùng. Nếu vừa chỉnh phương pháp vừa nhìn test thì kết quả bị "lạc quan" giả tạo.
- **Chia theo review:** các vế của cùng một review (cùng người viết, cùng khách sạn) không được nằm ở cả hai bộ. Nếu không, mô hình được chỉnh trên dev sẽ có lợi thế giả trên test. Hiện tượng này gọi là **rò rỉ dữ liệu (data leakage)**.
- **Vì sao không dùng LLM để gán bộ test:** nếu LLM là một trong hai phương pháp được so sánh, dùng nó để tạo "đáp án" là **vòng lặp**: LLM được chấm bằng chính nhãn của nó, kết quả thiên vị.
- **Cỡ test ~1.000 vế:** sai số chuẩn của accuracy = √(p(1−p)/n) ≈ √(0,85×0,15/1000) ≈ 1,1 điểm %, tức khoảng tin cậy ±2,2 điểm %, đủ để phân biệt hai phương pháp chênh nhau vài điểm %.

### Cohen's kappa (κ): độ đồng thuận giữa hai người gán
- **Công thức:** **κ = (p_o − p_e) / (1 − p_e)**
  - p_o = tỷ lệ vế hai người gán **giống nhau**;
  - p_e = tỷ lệ giống nhau **do ngẫu nhiên**, tính từ tần suất mỗi nhãn của từng người.
- **Vì sao không dùng tỷ lệ trùng:** nếu 80% vế là tích cực, hai người gán bừa cũng trùng nhau rất nhiều. Kappa trừ phần trùng do ngẫu nhiên này.
- **Thang đọc (Landis & Koch, 1977):** 0,41–0,60 trung bình; 0,61–0,80 khá (substantial); 0,81–1 gần như hoàn hảo.
- **Dùng để:** chứng minh nhãn gán tay đáng tin, tức là hướng dẫn rõ ràng, không phụ thuộc cảm nhận một người.

### Ma trận nhầm lẫn, Precision, Recall, F1
- **Ma trận nhầm lẫn:** bảng hàng = nhãn đúng, cột = nhãn dự đoán. Nhìn vào là biết phương pháp hay nhầm lớp nào sang lớp nào, ví dụ tiêu cực bị đoán thành trung tính.
- **Precision** (độ chính xác) = TP/(TP+FP): trong các vế bị đoán là "tiêu cực", bao nhiêu % đúng là tiêu cực.
- **Recall** (độ phủ) = TP/(TP+FN): trong các vế thật sự tiêu cực, bắt được bao nhiêu %.
- **F1** = 2·P·R/(P+R): trung bình điều hòa của P và R, cao khi cả hai cùng cao.

### Macro-F1 và F1 lớp tiêu cực
- **Macro-F1** = trung bình cộng F1 của 3 lớp, mỗi lớp có trọng số như nhau.
- **Vì sao không dùng accuracy:** dữ liệu lệch, khoảng 77% review là 4–5 sao. Một phương pháp đoán "tích cực" cho tất cả vẫn có accuracy cao mà vô dụng. Macro-F1 phạt việc bỏ qua lớp ít.
- **F1 lớp tiêu cực:** với du khách, phát hiện đúng **lời chê** là quan trọng nhất ("phòng bẩn", "nhân viên thô lỗ"), nên báo cáo riêng chỉ số này.

### Kiểm định McNemar: so sánh hai phương pháp trên cùng bộ test
- **Là gì:** kiểm định cho **dữ liệu ghép cặp**, khi hai phương pháp cùng dự đoán trên cùng các vế.
- **Cơ chế:** chỉ xét các vế mà hai phương pháp **cho kết quả đúng/sai khác nhau**:
  - b = số vế A đúng, B sai; c = số vế A sai, B đúng.
  - **χ² = (|b − c| − 1)² / (b + c)**, 1 bậc tự do. Nếu b + c nhỏ (< 25) thì dùng kiểm định nhị thức chính xác.
- **Vì sao không so Macro-F1 trực tiếp:** chênh nhau 2 điểm % có thể do ngẫu nhiên. McNemar trả lời câu hỏi "chênh lệch có ý nghĩa thống kê không?".

---

## 6. Hai phương pháp gán cảm xúc (dự kiến)

### PhoBERT (bản `wonrax/phobert-base-vietnamese-sentiment`)
- **Là gì:** PhoBERT (Nguyen & Nguyen, 2020, VinAI) là **mô hình ngôn ngữ tiền huấn luyện cho tiếng Việt**, kiến trúc RoBERTa (họ Transformer/BERT), được huấn luyện trên khoảng 20GB văn bản tiếng Việt. Bản `wonrax/…` là PhoBERT đã được **tinh chỉnh (fine-tune)** cho phân loại cảm xúc 3 lớp: tiêu cực / tích cực / trung tính.
- **Cơ chế:**
  1. Câu được tách thành token.
  2. Các lớp Transformer dùng cơ chế **self-attention**: mỗi từ "nhìn" các từ khác trong câu để hiểu ngữ cảnh. Ví dụ "không" đứng trước "sạch" làm đổi nghĩa.
  3. Một lớp phân loại + softmax cho ra xác suất 3 nhãn; chọn nhãn có xác suất cao nhất.
- **Ưu điểm:** chạy nhanh, miễn phí, kết quả ổn định (cùng đầu vào thì cùng đầu ra), chạy được trên Kaggle.
- **Nhược điểm:** chỉ giỏi trong phạm vi dữ liệu nó được tinh chỉnh; dễ nhầm với mỉa mai, từ lóng, câu hàm ý.
- **Cần kiểm tra trước khi nói:** dữ liệu mô hình được tinh chỉnh (xem trang Hugging Face của mô hình), và PhoBERT gốc yêu cầu **tách từ** trước (RDRSegmenter/VnCoreNLP). Đọc kỹ hướng dẫn của bản `wonrax` xem có cần bước này không.

### Mô hình ngôn ngữ lớn (LLM)
- **Là gì:** mô hình Transformer rất lớn (hàng tỷ tham số), huấn luyện để dự đoán từ tiếp theo trên lượng văn bản khổng lồ, sau đó được tinh chỉnh để làm theo chỉ dẫn.
- **Cơ chế khi gán cảm xúc:** **zero-shot hoặc few-shot prompting**. Đưa vào lời dặn (định nghĩa 3 nhãn, có thể kèm vài ví dụ lấy từ bộ dev), rồi yêu cầu mô hình trả về một nhãn cho mỗi vế. Đặt nhiệt độ (temperature) = 0 để kết quả ổn định nhất có thể.
- **Ưu điểm:** hiểu ngữ cảnh, hàm ý, mỉa mai tốt hơn; không cần dữ liệu huấn luyện.
- **Nhược điểm:** tốn chi phí và thời gian; kết quả có thể thay đổi giữa các lần chạy hoặc phiên bản; khó giải thích.
- **Vì sao so sánh hai phương pháp này:** đại diện cho hai hướng là **mô hình chuyên biệt nhỏ, đã tinh chỉnh** và **mô hình tổng quát lớn, không tinh chỉnh**. Kết quả trả lời câu hỏi thực tiễn: doanh nghiệp hoặc dashboard nên dùng hướng nào, xét cả độ chính xác lẫn chi phí.

---

## 7. Công cụ
- **Apify:** nền tảng chạy các "actor" thu thập dữ liệu web.
  - `compass/crawler-google-places`: lấy danh sách địa điểm.
  - `compass/google-maps-reviews-scraper`: lấy review, tính phí 0,6 USD/1.000 review.
- **pandas, matplotlib, scipy:** xử lý bảng, vẽ biểu đồ, kiểm định thống kê. Mọi bước viết thành notebook có `random_state = 42`, chạy lại cho cùng kết quả (**tính tái lập**).
- **Streamlit:** công cụ dựng dashboard cuối cùng (`dashboard/app.py`).

---

## Tài liệu tham khảo nên trích
- Cochran, W. G. (1977). *Sampling Techniques* (3rd ed.). Wiley.
- Lohr, S. L. (2021). *Sampling: Design and Analysis* (3rd ed.). CRC Press.
- Landis, J. R., & Koch, G. G. (1977). The measurement of observer agreement for categorical data. *Biometrics*, 33(1), 159–174.
- Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 37–46.
- McNemar, Q. (1947). Note on the sampling error of the difference between correlated proportions or percentages. *Psychometrika*, 12(2), 153–157.
- Nguyen, D. Q., & Nguyen, A. T. (2020). PhoBERT: Pre-trained language models for Vietnamese. *Findings of EMNLP 2020*.
- Unicode Consortium. *Unicode Standard Annex #15: Unicode Normalization Forms*.
