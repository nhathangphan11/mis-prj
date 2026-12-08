# Dashboard phân tích đánh giá trực tuyến – khách sạn Đà Nẵng

```
mis-prj/
├── data/
│   ├── places/                         # danh sách cơ sở lưu trú (Apify compass/crawler-google-places)
│   │   ├── danang_places_run1_2.json   # đã gộp + bỏ trùng lần chạy 1 và 2 (1.700 cơ sở)
│   │   └── raw/                        # dữ liệu thô từng lần chạy
│   │       ├── places_run1_2026-10-28.json
│   │       └── places_run3_2026-11-15.json
│   ├── reviews/                        # review thô (Apify compass/google-maps-reviews-scraper, Agoda, Traveloka)
│   ├── processed/                      # do notebook sinh ra
│   │   ├── reviews_clean.csv           #   review tiếng Việt đã làm sạch (notebook 03)
│   │   └── clauses.csv                 #   vế + khía cạnh (notebook 04)
│   └── annotation/                     # gán nhãn tay theo cặp (vế, khía cạnh), thang 5 mức – FILE NGƯỜI GÁN SỬA
│       ├── annotation_guideline.md     #   hướng dẫn gán nhãn 5 mức
│       ├── train_set.xlsx              #   3.171 cặp – bộ huấn luyện, nhãn gợi ý của LLM, người gán duyệt
│       ├── dev_set.xlsx                #   578 cặp – nhãn gợi ý của LLM, người gán duyệt lại
│       ├── test_set.xlsx               #   1.288 cặp – NGƯỜI gán, sau khi chốt hướng dẫn
│       ├── test_overlap_annotator2.xlsx#   249 cặp – người gán thứ 2 (tính kappa)
│       ├── review_split.csv            #   review nào thuộc bộ nào – ĐÓNG BĂNG, đừng xóa sau khi đã gán
│       ├── split.csv                   #   cặp (vế, khía cạnh) nào thuộc bộ nào
│       └── backup/                     #   bản sao file nhãn trước mỗi lần chuyển nhãn
├── notebooks/
│   ├── 01_preprocess_sampling.ipynb    # gộp, làm sạch, khung mẫu, chọn mẫu phân tầng
│   ├── 02_check_google_reviews.ipynb   # kiểm tra review Google đã đủ chưa, tạo file chạy bù
│   ├── 03_clean_reviews.ipynb          # làm sạch, lọc review tiếng Việt
│   ├── 04_aspect_clauses.ipynb         # tách vế, gán khía cạnh bằng từ điển, kiểm chứng từ điển bằng tần suất từ
│   ├── 05_annotation_sets.ipynb        # tạo bộ train/dev/test (cặp vế–khía cạnh) để gán nhãn tay
│   └── 07_absa_models.ipynb            # so sánh 7 mô hình (BiLSTM, PhoBERT, XLM-R, trọng số lớp…), chọn trên dev
├── src/
│   ├── absa_models.py                  # huấn luyện mô hình: python3 src/absa_models.py --eval-set dev|test
│   ├── predict_all.py                  # dự đoán toàn bộ cặp → output/tableau/ (dữ liệu dashboard)
│   └── build_powerbi.py                # tạo dự án Power BI → powerbi/
├── dashboard/
│   └── app.py                          # DASHBOARD CHÍNH (Streamlit): streamlit run dashboard/app.py
├── docs/
│   ├── streamlit_dashboard.md          # hướng dẫn chạy / đưa dashboard Streamlit lên web
│   ├── powerbi_dashboard.md            # hướng dẫn bản Power BI (phương án thay thế)
│   └── tableau_dashboard.md            # hướng dẫn dựng dashboard bằng Tableau (phương án thay thế)
├── powerbi/
│   └── DaNang_ABSA.pbip                # bản Power BI (phương án thay thế, chưa mở thử)
└── output/
    ├── apify/                          # đầu vào để crawl review
    │   ├── apify_input_test.json       #   chạy thử 3 cơ sở
    │   ├── apify_input.json            #   chạy chính thức 142 cơ sở × 100 review
    │   ├── apify_input_resume.json     #   chạy bù các cơ sở còn thiếu (notebook 02 tạo)
    │   ├── place_ids.txt
    │   └── urls.txt
    ├── sample/                         # khung mẫu, mẫu, bảng tóm tắt theo tầng
    │   ├── hotel_sample.csv            #   mẫu gốc (notebook 01)
    │   ├── hotel_sample_final.csv      #   mẫu sau thay thế – DÙNG CHO CÁC BƯỚC SAU (notebook 02)
    │   └── replacements.csv            #   nhật ký thay thế cơ sở (đưa vào báo cáo)
    ├── models/                         # kết quả mô hình: results_<bộ>.csv, predictions_<bộ>.csv, log
    ├── tableau/                        # dữ liệu dashboard (fact + dim CSV) – dùng cho Streamlit, Power BI, Tableau
    └── figures/                        # biểu đồ cho báo cáo
```

## Quy ước đặt tên
- Dữ liệu thô tải từ Apify: `<nguồn>_<lần chạy hoặc nội dung>_<YYYY-MM-DD>.json`,
  ví dụ `data/reviews/google_reviews_2026-11-16.json`.
- Notebook đánh số theo thứ tự chạy: `01_…`, `02_…`.
- Thư mục `output/` do notebook tự sinh ra, có thể xóa và chạy lại notebook để tạo lại.
