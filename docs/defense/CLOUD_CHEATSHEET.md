# Các con số cần nhớ

- Sydney ap-southeast-2 theo SAM. Năm hàm Python 3.13 x86_64, ba hàm API mặc định 256 MiB / 15 giây. Parser 512 MiB / 120 giây. Worker 512 MiB / 30 giây.
- HTTP API 25 yêu cầu mỗi giây, burst 50. JWT qua gateway, nhóm admin qua handler. CORS riêng API và S3. Form ký 300 giây, tối đa 10 MiB, 10.000 dòng, 1.000 ký tự mỗi câu.
- SQS batch tối đa 10, đồng thời tối đa 5 invocation, lease 120 giây, visibility 180 giây, maxReceiveCount 3, giữ queue 4 ngày và DLQ 14 ngày. Log 14 ngày. Không phải mọi FAILED đều vào DLQ.
- DynamoDB PAY_PER_REQUEST. GSI1 theo nhãn, GSI2 theo tháng hoặc lịch sử lô, GSI3 theo lô và trạng thái. 10 khóa shard có thể có, không đảm bảo 10 phân vùng.
- Demo sạch cho 3 tích cực, 5 tiêu cực, 0 trung tính, 3 hỗn hợp. Hài lòng 27,3%, cần chú ý 72,7%. Tập khó 22/40, macro-F1 0,5524. 5.000 dòng chỉ kiểm tra parser.
- Chưa có số tiền thực hoặc minh chứng triển khai mới. Xem CLOUD_AUDIT, COST_ANALYSIS và MANUAL_SCREENSHOT_GUIDE.
