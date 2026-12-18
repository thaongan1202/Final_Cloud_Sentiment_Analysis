# Bản đồ tích hợp

Mọi tên logic thuộc backend/template.yaml trừ nơi ghi riêng. Cột bằng chứng phân biệt khai báo và chạy trên Moto. Chưa có xác minh live.

|Dịch vụ và mục đích|Điểm tích hợp và dòng dữ liệu|Bằng chứng|Nếu lỗi và cách ứng phó|Biến chi phí|
|---|---|---|---|---|
|Amplify Hosting phát SPA|amplify.yml → npm ci → dist → trình duyệt|Build Vite|Không tải trang mới, dùng local|Build và truyền|
|Cognito định danh|UserPool, AdminGroup, auth.js login → ID token|Cấu hình|Không cấp phiên, chờ phục hồi|Người hoạt động|
|HTTP API chặn truy cập|HttpApi.CognitoJwt → 12 route → 3 API|SAM lint|401/403 hay 5xx, kiểm tra stage và token|Request|
|Lambda thực thi|5 app.lambda_handler + CommonLayer → VADER/YAKE|SAM build, T10/T14|Timeout, kiểm tra log và lease|Lượt gọi, GB·s|
|S3 nhận file trực tiếp|UploadBucket, _handle_create_import → form 300 s → ObjectCreated|T14 put_object giả lập|Lô có thể dừng CREATED, tạo lại sau kiểm tra|Dung lượng và request|
|SQS đệm tải|ReviewQueue → worker, ReviewDLQ giữ 14 ngày|T14, DLQ chỉ SAM|PENDING tăng, xem backlog và phát lại có kiểm soát|Request|
|DynamoDB lưu và tổng hợp|FeedbackTable → commit_done_review_transaction → summary|T08/T13/T14|Không ghi được, không khẳng định lưu, đối soát sau phục hồi|Đọc ghi, GSI, lưu trữ|
|IAM cấp quyền|Policies SAM → role cho Lambda|Khai báo|AccessDenied, rà quyền theo từng action|Không có số đo|
|CloudFormation quản lý stack|samconfig.toml → SAM → tài nguyên|Build local|Không cập nhật được, xem events|Tài nguyên được tạo|
|CloudWatch quan sát|5 LogGroup 14 ngày, FeedbackDashboard, DlqNotEmptyAlarm, WorkerErrorsAlarm|Khai báo|Thiếu cảnh báo, xem queue và API|Log, metric, alarm|
|SNS gửi cảnh báo|AlarmTopic → AlarmEmailSubscription nếu có email|Điều kiện HasAlarmEmail|Không nhận thư, kiểm tra xác nhận|Thông báo|
