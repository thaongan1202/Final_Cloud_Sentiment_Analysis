# Hướng dẫn vấn đáp theo phân công của nhóm

Mỗi người trình bày một luồng của mình, một ca lỗi và một luồng của người khác. Các mũi tên dưới đây tương ứng điểm vào → hàm điều phối → xử lý → dữ liệu → phản hồi. Hệ thống không có lớp Controller hoặc Repository riêng. Xem sơ đồ 01–09 trong docs/diagrams.

### M1 • Phạm Thị Thảo Ngân • Phiên và hạ tầng

Login.submit → auth.login → Cognito → getIdToken → HTTP API CognitoJwt → admin_api → handler hoặc 401/403. User Pool giữ danh tính, không truy vấn bảng phản hồi để cấp quyền. Mở template.yaml ở UserPool, HttpApi và Policies. Giải thích vì sao dùng dịch vụ quản lý phiên, vì sao CORS không cấp quyền, và định dạng nhóm nào đã thử. Nếu thay role, đồng bộ nhóm và guard rồi kiểm tra T15. Điểm yếu là chưa xác minh claims và IAM thật.

### M2 • Tô Thủy Tiên • Nhập tay và NLP

POST /reviews → api_reviews.lambda_handler → _handle_create_review → validate_review_input → analyze_text → compute_needs_review → db.commit_done_review_transaction → FeedbackTable → 201. Khi lỗi, mark_review_failed và retry có điều kiện. Mở analyzer.py để giải thích ngưỡng, text_utils.py để thay quy tắc và T10–T11 để thử. Mô hình chạy trong Lambda, dùng lại được ở worker nhưng khó nhận ra mỉa mai.

### M3 • Lâm Ngọc Yến Vy • Tiếp nhận, worker và thống kê

POST /imports → _handle_create_import → get_table ghi IMP → generate_presigned_post → trình duyệt gửi tệp. S3 → csv_parser.lambda_handler → parse_csv_bytes → _put_pending_idempotent → REV → _send_batch_with_retry → SQS. Tách đường tệp lớn nhưng có giới hạn timeout. Có thể thêm kiểm tra cột bằng T17.

SQS → sentiment_worker.lambda_handler → claim_review_for_processing → analyze_text → commit_done_review_transaction → maybe_finalize_import → batchItemFailures. Retry qua POST /imports/{id}/retry-failed → _handle_retry_failed → _reset_for_retry → DDB + SQS. Tách giao dịch khỏi gửi tin nên phải thử T19. Mở T18 để giải thích stale read.

GET /dashboard/* → api_dashboard.lambda_handler → _handle_summary, _handle_timeseries hoặc _handle_keyphrases → get_table.query → JSON. Bộ đếm giảm lượng đọc nhưng ghi nhiều. Thay top 20 cần đổi cả giao diện và API, kiểm tra T08 và U5.

### M4 • Trần Thị Quế Trân • Giao diện và kiểm duyệt

App → Reviews.load → api.listReviews → GET /reviews → _handle_list_reviews → GSI1/GSI2 → items và nextCursor. toggleFlag → PATCH → _handle_patch_review → UpdateItem → needsReview. requestId tránh hiển thị kết quả cũ. Thử U4 khi thay bộ lọc. Không có tìm toàn văn.

Imports.upload → createImport → uploadToS3 → watch → GET /imports/{id} → _handle_get_import → IMP và GSI3 → trạng thái. Dashboard.load → ba GET → Recharts. Polling đơn giản nhưng có chi phí và độ trễ. Chỉ rõ VITE_USE_MOCK và mock.js khác bộ thử Playwright dùng handler. Khi đổi pollMs, kiểm tra cleanup khi rời trang.

### Kiểm tra trực tiếp trên mã mới

- Ngân mở U6, giải thích khác biệt giữa phiên không hợp lệ và tài khoản thiếu nhóm admin.
- Tiên mở T21, phân biệt nhãn MIXED với cờ SUSPECTED_IRONY, giải thích 22/40 và 196/350 đo hai việc khác nhau.
- Vy mở T25–T26, chỉ cách xử lý ba lượt 10, 10, 1 và nguyên nhân chỉ phát lại tin lỗi.
- Trân mở T27, giải thích vì sao trang rỗng vẫn có thể còn nextCursor và cách ngăn kết quả cũ thay dữ liệu mới.
