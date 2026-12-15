# M4 – Checklist kiểm thử đầu-cuối (E2E, thủ công) – v2 theo ADR-01 (ap-southeast-2, 10 MB / 10.000 dòng)

Người thực hiện **không** nên là người viết chức năng (X5). Mỗi dòng ghi EV-xx vào `docs/evidence/`.
Mẫu bằng chứng: mã mục · ngày giờ · người làm · thao tác · ARN/ID · kết quả · ảnh/log.

| ID | Bước | Kỳ vọng | Đạt? | EV |
|---|---|---|---|---|
| C01 | Mở URL Amplify trên máy/trình duyệt khác; xem build trong Amplify console | Trang tải được, build thành công | ☐ | |
| E01 | Truy cập khi chưa đăng nhập; gọi API không token (curl) | Về trang đăng nhập / 401 (C21) | ☐ | |
| E02 | Đăng nhập tài khoản admin (lần đầu: đổi mật khẩu) | Vào Dashboard | ☐ | |
| E03 | Luồng A: nhập 1 bình luận tiếng Anh → Phân tích | Hiện nhãn, tin cậy, key phrases; item xuất hiện trong DynamoDB (C09) | ☐ | |
| E04 | Dashboard trước/sau E03 | Tổng +1 đúng nhãn (C10) | ☐ | |
| E05 | Bình luận rỗng / > 1.000 ký tự / tiếng khác | UI chặn hoặc BE trả 400 | ☐ | |
| E06 | Luồng B: upload `sample_reviews_10.csv` | PROCESSING → COMPLETED; processed + failed = validRows (C11, C12) | ☐ | |
| E07 | Upload file > 10 MB / không phải .csv | UI báo lỗi; API trả FILE_SIZE_OUT_OF_RANGE / ONLY_CSV_ALLOWED; S3 từ chối nếu vượt (C22) | ☐ | |
| E08 | File có dòng thiếu `text` / sai mã hóa ANSI | invalidRows, errorSamples đúng; dòng hợp lệ vẫn xử lý (C13) | ☐ | |
| E09 | Import `eval/demo_small_20.csv`, rồi `eval/demo_large_5000.csv` | Hoàn tất, processed + failed = validRows, dashboard khớp; ghi thời gian xử lý (C11) | ☐ | |
| E10 | Dashboard hiển thị đủ 4 nhãn (có MIXED) | Nhóm "Hỗn hợp" hiện (C14) | ☐ | |
| E11 | Top từ khóa theo từng nhãn | Cụm tiếng Anh + số lần (C15) | ☐ | |
| E12 | Bình luận: lọc nhãn, lọc tháng (theo ngày `created_at`), tìm chuỗi con | Kết quả đúng phạm vi (C16) | ☐ | |
| E13 | Bật "chỉ cần kiểm tra" | MIXED/điểm thấp có lý do (C17) | ☐ | |
| E14 | Gắn/bỏ cờ thủ công | PATCH thành công, UI cập nhật | ☐ | |
| E15 | Review FAILED → Thử lại; import → "Thử lại các dòng lỗi" | Chuyển DONE, bộ đếm đúng (F2) | ☐ | |
| E16 | Để token hết hạn → thao tác | Về trang đăng nhập, không treo | ☐ | |
| E17 | Mở dev tools → Network/Console | Không lộ token trong URL; không lỗi CORS | ☐ | |
| E18 | Rà log mẫu CloudWatch | Không có nội dung bình luận (C25) | ☐ | |
| E19 | Demo thử toàn đội ×2 có bấm giờ (X7) | Ghi sự cố gặp phải | ☐ | |
