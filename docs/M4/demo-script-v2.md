# M4 – Kịch bản demo (≈10 phút)

> Chạy trên stack `demo`, region **ap-southeast-2** (ADR-01), đăng nhập lại ngay trước demo (token hết hạn). Dữ liệu nào chạy trực tiếp / chạy trước phải nói rõ (mục 8.5).

## Chuẩn bị (trước 30 phút)
- [ ] Đăng nhập, mở sẵn 5 tab: Dashboard, Phân tích, Import, Bình luận, AWS Console (CloudFormation / CloudWatch / SQS DLQ).
- [ ] Đã import sẵn `eval/demo_small_20.csv` (dữ liệu phòng sự cố) và có sẵn `frontend/sample-data/sample_reviews_10.csv` (ngày 12/2026). Lưu ý file eval có ngày 2022–2023.
- [ ] Có ít nhất 1 review MIXED và 1 NEGATIVE trong dữ liệu.
- [ ] Video + ảnh chụp log dự phòng; Wi-Fi cá nhân.
- [ ] Chạy "làm nóng" 1 bình luận trước để tránh cold start.

## Trình tự
| # | Thời gian | Thao tác | Điểm cần nói |
|---|---|---|---|
| 1 | 0:00 | Giới thiệu sơ đồ kiến trúc (mục 5.1) | 5 Lambda, mỗi cái một trách nhiệm; SQS+DLQ, Cognito. Nói rõ: Comprehend bị SCP chặn (EV-01) → thay bằng VADER + YAKE trong Layer (ADR-01) |
| 2 | 1:00 | Mở URL Amplify chưa đăng nhập → bị chặn; đăng nhập Cognito | JWT authorizer; gọi API không token → 401 (C21) |
| 3 | 2:00 | **Luồng A**: nhập "Great sound, but the ear cushions are uncomfortable." → Phân tích | Kết quả đồng bộ: nhãn, 4 điểm, key phrases. Đã chạy thử bằng code `analyzer.py` của nhóm: câu này ra **MIXED** (điểm 0,46 < 0,55) → cờ "Nhãn hỗn hợp" + "Độ tin cậy thấp"; key phrases: great sound, ear cushions |
| 4 | 3:00 | Sang Dashboard: số liệu +1 | Dashboard chỉ đọc DynamoDB (bộ đếm), không gọi lại AI (C10) |
| 5 | 4:00 | **Luồng B**: upload `sample_reviews_10.csv` | Upload thẳng S3 bằng presigned POST, không qua Lambda |
| 6 | 4:30 | Màn hình Import: PROCESSING → COMPLETED, thanh tiến độ | S3 → csv-parser → SQS → worker; polling 3 giây, không WebSocket (C12) |
| 7 | 5:30 | Thử file lỗi (vượt 10 MB, không phải .csv, hoặc có dòng thiếu text) | Bị từ chối / vào invalidRows + errorSamples (C13) |
| 8 | 6:00 | Bình luận: **chọn đúng tháng của dữ liệu** (lọc theo ngày `created_at`, không phải ngày import), lọc "Hỗn hợp", bật "Chỉ hiện cần kiểm tra", tìm 1 từ có trong dữ liệu | 4 nhãn kể cả MIXED; tìm kiếm là FilterExpression, giới hạn đã biết (C16, C17) |
| 9 | 7:00 | Dashboard: top từ khóa theo nhãn | Cụm tiếng Anh, gán theo nhãn cả review → hạn chế (C15) |
| 10 | 8:00 | Console: CloudWatch dashboard + log có requestId; SQS DLQ = 0 | Giám sát, alarm DLQ → SNS (C26–C28) |
| 11 | 9:00 | Nói về đánh giá chất lượng (số đo thật từ `eval/evaluate.py` trên `test_350.csv`) và chi phí đo thực tế (chi phí AI = 0) | Chỉ nêu số đã đo, kèm số mẫu, kappa; không đo thì nói "chưa có" |
| 12 | 9:30 | Điểm yếu & hướng mở rộng | VADER dựa trên từ điển (kém với mỉa mai), tìm kiếm không scale, chưa test tải |

## Kịch bản sự cố
| Sự cố | Xử lý |
|---|---|
| Token hết hạn / 401 | App tự về trang đăng nhập → đăng nhập lại |
| Lambda lỗi / timeout | Chuyển sang dữ liệu đã xử lý trước + video; nói rõ đây là dữ liệu chạy trước. Mất mạng hoàn toàn: chạy frontend local với `VITE_USE_MOCK=true` và nói rõ là dữ liệu mẫu |
| Import chậm | Mở console SQS cho thấy message đang được tiêu thụ; chuyển sang import 100 dòng đã có |
| Mất mạng | Video dự phòng + ảnh log (EV-xx) |

## 3 câu hỏi M4 phải trả lời được (X4)
1. Vì sao upload bằng presigned POST thay vì qua API? (mục 15.1 câu 7)
2. Frontend biết import xong bằng cách nào? (polling `GET /imports/{id}`)
3. Vì sao mẫu số dashboard chỉ tính DONE và MIXED không gộp vào Trung tính? (mục 7.6)
