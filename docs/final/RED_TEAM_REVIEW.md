# Phản biện trước buổi bảo vệ

1. **“Đâu là bằng chứng AWS đang chạy?”** SAM build chỉ tạo gói. EV-01 chỉ ghi quyền lúc kiểm tra. Chỉ trình bày trạng thái hiện có, chuẩn bị ảnh stack và một lô theo cùng mã nếu có quyền.
2. **“Ảnh đề chữ mock, sao tin số liệu?”** Mở capture_ui.py để chỉ rõ Playwright dùng phiên mẫu, claims mẫu, chuyển fetch vào handler chạy với Moto và gọi VADER/YAKE thật. Đối chiếu 11 REV. Không dùng chế độ mock toàn bộ để đo.
3. **“Đúng 55% thì có dùng được không?”** Không dùng làm căn cứ tự động xử lý khiếu nại. Phân tích 6 câu tiêu cực bị gán tích cực. Cần tập đại diện, hai người gán nhãn và so sánh trước khi quyết định mức chấp nhận.
4. **“Có bảo đảm đúng một lần?”** Chỉ bảo vệ một số hiệu ứng theo reviewId. Hai lô khác mã vẫn có thể trùng nội dung. Ghi DDB và gửi SQS là hai thao tác. Chỉ T14 và T18 không chứng minh mọi tình huống đồng thời.
5. **“Mười nghìn dòng có hoàn tất không?”** Cấu hình 10.000 không phải kết quả. E2 chỉ đọc 5.000 dòng. Cần tính thời gian đến trạng thái cuối, đo hàng đợi, throttle, số lỗi và đối soát.
6. **“Chia SK đã hết nghẽn chưa?”** Nhiều SK vẫn cùng PK, mục theo lô và ngày có thể tranh chấp. Quan sát transaction conflict trước khi tăng worker.
7. **“Tại sao không có link deploy hay số tiền?”** Không tự suy ra từ Git. Chỉ ghi link đã truy cập và chi phí có khoảng thời gian cùng nguồn đối chiếu.
8. **“Ai thực hiện phần nào?”** Đối chiếu Bảng 0.1 và hướng dẫn vấn đáp theo tên từng người. Mỗi người cần giải thích mã đã được hỗ trợ tạo, làm lại thử nghiệm và tự xác nhận quy định liêm chính.
