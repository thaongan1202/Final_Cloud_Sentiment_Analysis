# ADR-01: Chuyển sang NLP nội bộ Lambda (Phương án 1), Region `ap-southeast-2` và Tối ưu xử lý dữ liệu lớn

- **Ngày:** 02/12/2026
- **Căn cứ:** Bằng chứng `EV-01` (`docs/evidence/EV-01-account-and-comprehend-check.md`) và xác nhận của giảng viên.

## 1. Bối cảnh
1. Tài khoản AWS Free Plan (`settings.aws.com`) gán cố định region **`ap-southeast-2` (Sydney)** và áp dụng Service Control Policy (`p-fqfmn96r`) chặn `comprehend:DetectSentiment` / `comprehend:DetectKeyPhrases` (`explicit deny`).
2. Toàn bộ 11 dịch vụ hạ tầng còn lại (`Amplify`, `Cognito`, `API Gateway`, `Lambda`, `CloudFormation`, `S3`, `SQS`, `DynamoDB`, `SNS`, `CloudWatch`, `IAM`) đều hoạt động bình thường trên `ap-southeast-2`.
3. Giảng viên xác nhận Amazon Comprehend chỉ là gợi ý, được phép thay bằng phương án miễn phí và khuyến khích xử lý được tập dữ liệu lớn.

## 2. Quyết định kiến trúc
1. **Region triển khai:** Chuyển toàn bộ tài nguyên từ `ap-southeast-1` sang **`ap-southeast-2`**.
2. **Thay Amazon Comprehend bằng NLP nội bộ trong Lambda Layer `common` (Phương án 1 — \$0):**
   - **Sentiment (`vaderSentiment`):** Phân tích văn bản tiếng Anh ra 4 điểm `pos`, `neu`, `neg`, `compound`, ánh xạ minh bạch sang 4 nhãn `POSITIVE`, `NEGATIVE`, `NEUTRAL`, `MIXED` (có phát hiện `MIXED` khi đồng thời có cả điểm tích cực và tiêu cực vượt ngưỡng) kèm phân bố xác suất 4 lớp `scores{positive, negative, neutral, mixed}`.
   - **Key Phrases (`yake` + chuẩn hóa Mục 7.7):** Trích xuất cụm từ khóa tiếng Anh kèm điểm tin cậy (chuyển đổi độ liên quan YAKE sang thang tin cậy `0..1` nhất quán để hiển thị và lọc ngưỡng).
   - **Lợi ích:** \$0 chi phí AI, không bị rate-limit ngoài AWS, giữ nguyên toàn bộ 5 Lambda, Layer `common`, luồng A/B và bảng DynamoDB.
   - **Đánh đổi:** Mô hình dựa trên từ điển/quy tắc kém nhạy hơn Transformer với câu mỉa mai hoặc ngữ cảnh phức tạp; được đo định lượng bằng `eval/evaluate.py` trên tập dữ liệu thật có nhãn.
3. **Sửa chi tiết kỹ thuật `MaximumConcurrency` (Mục 8.5):**
   - SQS Event Source Mapping chỉ chấp nhận `MaximumConcurrency` trong khoảng `2..1000` (không đặt được về `0`). Khi cần tạm dừng worker do lỗi cấu hình, tắt Event Source Mapping (`Enabled=false`) hoặc đặt `ReservedConcurrentExecutions=0` ở mức Lambda.
4. **Mở rộng xử lý dữ liệu CSV lớn (5.000 – 10.000+ dòng):**
   - Nâng mặc định `MAX_ROWS = 10000`, `MAX_FILE_BYTES = 10485760` (10 MB) qua biến môi trường.
   - `csv-parser` ghi `PENDING` bằng `batch_writer` và đẩy SQS theo cụm 10 tin bằng `SendMessageBatch` (có retry các entry trong `Failed`).
   - **Sharded Global Counter cho `STATS#GLOBAL`:** Thay vì dồn toàn bộ `TransactWriteItems` vào 1 item `STATS#GLOBAL / TOTALS` gây hot partition/xung đột transaction (Mục 7.5), chia thành 10 shard `TOTALS#0` .. `TOTALS#9` theo `hash(reviewId) % 10`. `api-dashboard` đọc `Query(PK="STATS#GLOBAL")` (tối đa 10 item, O(1)) và cộng tổng trước khi trả về.
