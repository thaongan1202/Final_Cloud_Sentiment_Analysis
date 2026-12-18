# Chi phí theo khối lượng

Chưa có hóa đơn, thông tin credit hay số đo thời gian Lambda trên AWS. Không kết luận 0 USD. VADER/YAKE chạy trong Lambda không phát sinh lệnh gọi Comprehend. Dùng [đơn giá Lambda](https://aws.amazon.com/lambda/pricing/) theo vùng và kỳ tính phí, cộng phí dịch vụ khác rồi trừ ưu đãi thực tế.

Với N dòng hợp lệ, không lỗi, parser gửi ceil(N/10) đợt, worker nhận ít nhất ceil(N/10) batch nếu mỗi batch đầy. Mỗi dòng tạo một REV, claim, có thể thêm lần cập nhật GSI3SK rồi giao dịch 4 + K item (0 ≤ K ≤ 10). Cần tính kích thước, giao dịch, ghi GSI và lượt đọc riêng. Không coi số item là đơn vị tính phí. Với 5.000 dòng đạt chuẩn có 500 lần gửi lý tưởng, chưa đo thực tế.

Lambda GB·s = tổng bộ nhớ GiB × thời lượng tính phí từng invocation. Cộng HTTP API, SQS, lưu và yêu cầu S3, DynamoDB, Amplify build và lưu lượng, Cognito, log, cảnh báo, dashboard và SNS. Dashboard mở 10 phút có khoảng 180 GET định kỳ cộng lượt đầu nếu không đổi bộ lọc. Đối chiếu Cost Explorer theo ngày và dịch vụ, tách credit. Ưu tiên đóng tab, giảm polling và đặt cảnh báo ngân sách khi chủ tài khoản cho phép.
