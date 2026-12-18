# Thẩm định AWS

Mức đã thấy là cấu hình và build SAM, test local với Moto. AWS CLI chỉ đọc DescribeStacks tại ap-southeast-2 trả NoCredentials. Chưa xác nhận deploy, địa chỉ public, phiên JWT, tải, chi phí, email hay khôi phục. EV-01 ghi các danh sách trống ở thời điểm kiểm tra cũ. Không dùng ảnh sơ đồ làm chứng cứ hoạt động.

- Mở rộng và chịu lỗi. Worker giới hạn 5 invocation đồng thời, mỗi batch 10, chạy từng bản ghi. Queue ẩn 180 giây, lease 120 giây, worker 30 giây. DLQ chỉ nhận tin còn bị trả lại theo chính sách. FAILED được worker ghi rồi xác nhận có thể không vào DLQ.
- Sẵn sàng. Một vùng, không có cơ chế chuyển vùng riêng. Dừng API khiến thao tác mới thất bại, queue có thể tiếp tục tiêu thụ. Parser có 120 giây, chưa đo tệp cực đại. Không có bằng chứng backup, PITR hay diễn tập phục hồi.
- Bảo mật. Bucket chặn công khai, AES256 và từ chối HTTP. JWT kiểm tra issuer/audience. Cần cưỡng chế nhóm và rà quyền CRUD rộng, quyền gửi SQS không dùng ở reviews. Không ghi raw text trong log_event. Nội dung vẫn ở S3 và DynamoDB, cần giới hạn lưu giữ.
- Chi phí và bảo trì. Một layer tái sử dụng được nhưng kéo cả NLP vào các API đọc. Query top từ khóa đọc mọi trang rồi sắp xếp. Chưa thấy tài nguyên Budgets dù README phân nhiệm. Chưa thấy cấu hình VPC, ALB, Auto Scaling group, DNS riêng, chứng chỉ riêng, CDN độc lập hay pipeline backend. Không bắt buộc bổ sung.
