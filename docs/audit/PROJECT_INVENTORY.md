# Hiện trạng mã nguồn

HEAD 7328f82 trên main. Các mốc 6ddccdb (nhãn người thứ nhất), 64081f0 (pipeline), 5021d01 (UI), be61972 (retry và giám sát) và commit kích hoạt Amplify không chứng minh deploy. Mẫu Word gốc quy định rubric và 3–5 SV. Thiết kế v1.1 §1 thuật lại đề GV, §3 liệt kê phạm vi nhóm. Thiếu bản giao đề và xác nhận đăng ký độc lập. Theo README nhóm có 4 vai trò. ADR-01 thay Singapore và Comprehend bằng Sydney và NLP tại Lambda. EV-01 chỉ chứng minh tình trạng quyền được nhóm ghi nhận ngày 02/12.

|Thư mục|Thành phần|Điểm kiểm tra|
|---|---|---|
|backend/functions|3 HTTP handler, csv_parser, sentiment_worker|app.py, lambda_handler cho từng thư mục|
|backend/layers/common|Python 3.13 x86_64 theo SAM, vaderSentiment 3.3.2, yake 0.4.8|common/config.py đọc env, db.py chuyển float sang Decimal, http_utils.py tuần tự hóa JSON|
|backend|template.yaml và samconfig.toml|CloudFormation qua SAM. Không thấy Dockerfile, máy chủ Spring, SQL, JPA hoặc migration|
|backend/tests và scripts|pytest, Moto, reconcile_stats.py|Gọi handler bằng event, so sánh chỉ số với Scan độc lập|
|frontend/src|React 18.3.1, Router 6.26.2, Recharts 2.12.7, Cognito SDK 6.3.12, Vite 5.4.8|App.jsx điều hướng, auth.js quản lý phiên, api.js chuyển JSON và FormData|
|eval|evaluate.py, label_helper.py, fetch_amazon_reviews_sample.py|40 ca có gold. Tệp 100 và 350 bản annotator1 chỉ có một người gán. Mẫu 20/5000 chưa chứng minh tải|
|docs|ADR, EV, M2, M4, sơ đồ cũ|Ưu tiên mã chạy. Ghi chú M4 nói bỏ productName đã cũ, parser thực tế đọc cột này|
