# Biên bản kiểm tra cuối ngày 18/12/2026

**Có thể diễn tập local. Chưa đủ căn cứ để nộp chính thức hoặc tuyên bố chạy AWS.**

## Phạm vi

Mẫu giảng viên tại gốc và bản thiết kế dự án phân tích cảm xúc là căn cứ hiện có. Không thấy assignment/. Hai ảnh do nhóm cung cấp xác định đề tài Phân tích cảm xúc và Phản hồi khách hàng (Sentiment Analysis), Nhóm 10, lớp 261CLCO432779_01. Giữ tên UTECommerce trên bản nội bộ theo yêu cầu đầu, dùng SentimentAnalysis trong ZIP. Không dựng chức năng mua hàng hoặc chuyển dự án sang Java. Mẫu Word gốc và ZIP cũ chưa theo dõi được giữ nguyên. Không push, merge, deploy hay gửi LMS.

## Nghiệm thu sau sửa

|Nhóm|Trạng thái|Minh chứng và giới hạn|
|---|---|---|
|GV1, M1–M2, M7|VERIFIED local|U2 và U3 qua React, handler và Moto. Upload AWS vẫn UNVERIFIED.|
|GV2, M3–M4|VERIFIED chức năng, PARTIAL chất lượng|T10 và E1. VADER + YAKE theo ADR, 22/40 đúng ở tập khó. Cần xác nhận phạm vi chính thức.|
|GV3, M5–M6, S3–S4|VERIFIED local|U5, T08, T14. 11 REV, tổng 11. Chưa thử tải trên Cloud.|
|M8 và S6|VERIFIED local|T01, T18–T20. Giảm nguy cơ ghi đè khi retry. Không tự phục hồi mọi dạng mất tin.|
|S1–S2, S5|VERIFIED local|U4, T16, T20. Không tuyên bố hỗ trợ tìm kiếm toàn văn.|
|S8–S9|PARTIAL|SAM, T14 và T15. Claims được cấp bởi fixture, không có JWT thật. Chưa xác minh DLQ.|
|W1|PARTIAL|Word 36 trang, PDF tương ứng và bản sao mẫu 3 trang. Đã điền thông tin Nhóm 10, lớp, GVHD và 100% theo phần việc mỗi người. Còn tên khoa và minh chứng AWS.|
|W2–W3|PARTIAL|Build đạt. Xem testing/TEST_RESULTS và cloud/CLOUD_AUDIT.|
|W4|UNVERIFIED|Chưa diễn tập với nhóm, không tự chấm.|

## Kiểm tra tệp

- Báo cáo dùng A4, lề 3/2/2/2 cm, thân bài Times New Roman 13, giãn 1,5. Mục lục Word cấp chương là trường TOC có kết quả lưu sẵn. Danh mục hình và bảng là danh sách tĩnh theo bản render. Sau khi chỉnh sửa cần cập nhật số trang và xuất lại PDF.
- Kiểm tra ảnh trang PDF, 18 ảnh chèn, 8 bảng, mục lục và số trang, 10 URL, 12 hàm API ở phụ lục và 7 tham chiếu hàm trong mẫu. Mẫu chỉ thay document.xml, giữ 5 bảng và nguyên văn cam kết. Tỷ lệ theo tính năng là ước lượng. Chưa có nội dung ký xác nhận.
- Chín ảnh thật tại evidence, trong đó bảy ảnh UI, một ảnh JSON, một ảnh nhật ký. Chín sơ đồ mới lưu trong diagrams từ 01 đến 09. Hai sơ đồ cũ của repo giữ nguyên, không dùng làm bằng chứng mới.
- submission có 52 tệp gồm 3 báo cáo và 49 tệp nguồn, test, mẫu đánh giá NLP và hướng dẫn. Không đưa bản thiết kế cũ, ZIP gốc, audit, bộ CSV lớn, .env, cache, khóa thật hoặc tài liệu vấn đáp vào gói. Đã kiểm tra tên đường dẫn và mẫu bí mật phổ biến, không phải cam kết tuyệt đối về mọi dạng dữ liệu nhạy cảm.
- ZIP tạm ngoài repo để thử giải nén, so khớp từng byte, compileall, pytest 29/29, npm ci, build, SAM lint/build thành công. Xem evidence/deployment/verification.txt. Đã tạo ZIP Nhóm 10 theo thứ tự MSSV trong ảnh đăng ký. Chạy lại kiểm thử, đánh giá NLP và build trực tiếp từ tệp giải nén. Phạm vi gói là dự kiến đến khi có hướng dẫn LMS.
