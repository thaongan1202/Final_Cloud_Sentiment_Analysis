# Hướng dẫn gán nhãn cảm xúc (4 lớp) — Mục 8.4

- **Nguồn dữ liệu:** Mẫu trích từ *Amazon Reviews 2023* (`McAuley-Lab/Amazon-Reviews-2023`, danh mục `Appliances`) cho mục đích nghiên cứu học thuật. Khi trích dẫn trong báo cáo, ghi rõ: Hou et al. (2024), *"Bridging Language and Items for Retrieval and Recommendation"*, `https://amazon-reviews-2023.github.io/`.
- **Nguyên tắc vàng:** Chỉ gán nhãn dựa trên **nội dung văn bản `text`**, **KHÔNG nhìn cột `rating` để suy nhãn** (vì điểm sao hay lệch với nội dung).

## Định nghĩa 4 nhãn

1. **`POSITIVE` (Tích cực):**
   - Bình luận thể hiện sự hài lòng rõ ràng, khen chất lượng/giao hàng/giá trị, hoặc khuyên mua, không có ý chê đáng kể.
   - *Ví dụ:* `"Fits perfectly and works great. Fast delivery!"`
2. **`NEGATIVE` (Tiêu cực):**
   - Bình luận phàn nàn, thất vọng, báo hỏng/sai mô tả/hoàn tiền, không có ý khen đáng kể.
   - *Ví dụ:* `"Stopped working after two days. Cheap plastic, waste of money."`
3. **`NEUTRAL` (Trung tính):**
   - Mô tả thuần túy sự việc, hỏi thông tin, nhận xét khách quan không nghiêng về khen hay chê, hoặc cảm xúc quá mơ hồ/ngắn không rõ thái độ.
   - *Ví dụ:* `"Arrived today. Installed on model X, dimensions match the listing."`
4. **`MIXED` (Hỗn hợp):**
   - Có **cả khen lẫn chê rõ ràng** trong cùng bình luận (thường nối bằng *but, however, although, except...*).
   - *Ví dụ:* `"Works well and looks sturdy, but the installation instructions are terrible."`

## Quy trình gán nhãn nhóm (Mục 8.4)
1. Hai thành viên gán độc lập vào 2 cột `annotator1_label` và `annotator2_label` trên `calibration_100.csv` và `test_350.csv` (dùng đúng 4 chuỗi viết hoa: `POSITIVE`, `NEGATIVE`, `NEUTRAL`, `MIXED`).
2. Chạy `python3 eval/evaluate.py --kappa eval/test_350.csv` để tính hệ số **Cohen's kappa**.
3. Mọi dòng có bất đồng giữa 2 người do **thành viên thứ 3** đọc và chốt vào cột `gold_label` (các dòng đồng thuận thì giữ nguyên vào `gold_label`).
4. Chỉ hiệu chỉnh ngưỡng trên `calibration_100.csv`; **không chỉnh tham số theo kết quả của `test_350.csv`**.
