# M4 – Khung báo cáo & slide (tổng hợp)

> Nguyên tắc (mục 11.6): mọi con số phải trỏ về một EV-xx hoặc nguồn rõ ràng. Số chưa đo → ghi "chưa có", không phỏng đoán. Không hứa điểm số.
> Hạn nộp: 00:00 thứ Tư 23/12/2026; nộp sớm 21/12 hoặc sáng 22/12. File zip `GroupXX_MSSV1_MSSV2_MSSV3_MSSV4[_MSSV5].zip` – **hỏi giảng viên** cách ghi với 4 MSSV và nội dung zip.

## A. Cấu trúc báo cáo (Word/PDF)
| Chương | Nội dung | Nguồn trong thiết kế | Người cung cấp |
|---|---|---|---|
| 1. Giới thiệu & yêu cầu | Đề bài [GV], phạm vi, giới hạn vận hành | Mục 1, 2 | M4 |
| 2. Kiến trúc AWS | Sơ đồ, vì sao 5 Lambda / SQS / Cognito, dịch vụ đã loại | Mục 4, 5 | M1 |
| 3. Luồng dữ liệu | Luồng A, B, vòng đời trạng thái, idempotency | Mục 6 | M3 |
| 4. Cơ sở dữ liệu | FeedbackTable, GSI, access pattern, bộ đếm | Mục 7 | M3 |
| 5. Pipeline phân tích | VADER + YAKE trong Layer (ADR-01), chuẩn hóa, needsReview, MIXED | Mục 8.1–8.3, ADR-01 | M2 |
| 6. Frontend | Màn hình, tích hợp Cognito/API/S3, polling, ảnh UI | `frontend/` | **M4** |
| 7. Triển khai | SAM, Amplify, CORS, thứ tự deploy, dọn dẹp | Mục 9 | M1 |
| 8. Bảo mật & giám sát | JWT, IAM, presigned POST, alarm, log | Mục 10 | M1 |
| 9. Kiểm thử & đánh giá chất lượng | F1–F7, S1–S6, E2E, accuracy/F1/kappa/ma trận nhầm lẫn | Mục 8.4, 11 | M2/M3/M4 |
| 10. Chi phí | Công thức, số đo thực tế vs ước tính | Mục 11.5, F.3 | M2 |
| 11. Hạn chế & hướng phát triển | 5 điểm yếu, quy mô, FilterExpression | Mục 15.2 | M4 |
| 12. Phân công & bằng chứng | Bảng M1–M4, checklist C01–C32 + EV | Mục 12, 14 | M4 |

## B. Dàn slide (≈15 slide, 10–12 phút)
1. Tiêu đề, nhóm, thành viên
2. Bài toán & yêu cầu giảng viên (3 bước nghiệp vụ)
3. Kiến trúc tổng thể (sơ đồ)
4. Vì sao 5 Lambda, SQS+DLQ, Cognito
5. Luồng A (đồng bộ)
6. Luồng B (bất đồng bộ) + idempotency/lease
7. Thiết kế DynamoDB & bộ đếm
8. Pipeline VADER + YAKE (ADR-01) & nhãn MIXED, cờ cần kiểm tra
9. Giao diện (ảnh chụp Dashboard / Import / Danh sách)
10. Demo trực tiếp (xem demo-script.md)
11. Bảo mật & giám sát
12. Kết quả kiểm thử & chất lượng (chỉ số đo thật, kappa, số mẫu)
13. Chi phí đo thực tế
14. Hạn chế đã biết & hướng mở rộng
15. Phân công & Q&A (10 câu hỏi mục 15.1)

## C. Danh sách tổng hợp trước khi đóng gói
- [ ] Checklist C01–C32 đều có EV-xx (trừ Could Have ghi rõ)
- [ ] Ảnh UI: đăng nhập, Dashboard 4 nhãn, Import PROCESSING/COMPLETED, Bình luận có cờ, top từ khóa
- [ ] Số liệu eval/ (M2) và chi phí (M2) đã chèn; khoảng tin cậy ±5 điểm với 300 mẫu
- [ ] Ghi tag git `v1.0-demo` và commit hash vào báo cáo
- [ ] Không có `.env`, access key, token, URL API thật trong zip
- [ ] Mở thử zip trên máy khác; nộp sớm và kiểm tra trạng thái "đã nộp"
- [ ] Mỗi thành viên trả lời được 3 câu phản biện ngoài phần của mình (X4)
