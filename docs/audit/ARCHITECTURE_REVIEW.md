# Kiến trúc và ranh giới kiểm chứng

Trình duyệt nhận ID token qua Cognito. HTTP API áp dụng CognitoJwt mặc định. Ban đầu UserPoolGroup admin được tạo nhưng handler không xét nhóm. Điều hướng App.jsx không phải kiểm soát quyền ở máy chủ. Đây là ứng dụng quản trị dùng chung dữ liệu, chưa có cô lập theo cửa hàng.

Mỗi route dùng dict sự kiện thay cho DTO. API reviews gọi analyzer và ghi giao dịch trực tiếp. API imports tạo IMP và ký POST. Bucket phát sự kiện cho parser, parser ghi REV có điều kiện trước khi gửi SQS. Worker chiếm lease và ghi DONE cùng thống kê. API dashboard chỉ đọc. Không có giao dịch phân tán bao trùm S3, DynamoDB và SQS. Cần cơ chế phát lại khi gửi dở.

Khóa REV theo dòng ngăn ghi đè do sự kiện trùng. Điều kiện claimId ngăn worker cũ hoàn tất sau khi hết quyền. Trước sửa, retry theo GSI3 không kiểm tra lại trạng thái gốc và trừ failed riêng lẻ. Một trang chỉ mục cũ có thể làm hồi sinh bản ghi DONE. Đọc nhất quán khi chốt lô giúp tránh bỏ lỡ lần cập nhật cuối. Chia SK thống kê giảm tranh chấp một item nhưng PK vẫn chung, STATS#DAY và IMP vẫn là điểm tập trung.

Thiết kế tách biệt hợp lý ở quy mô lớp học. Đổi lại, triển khai phụ thuộc quyền IAM, CORS ở hai nơi, event source và thư viện Linux. Không thể suy ra SLA từ test Moto.
