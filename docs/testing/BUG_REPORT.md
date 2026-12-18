# Lỗi phát hiện qua mã và hồi quy

Các lỗi được xác định bằng đọc mã. Ca ở cột kiểm tra xác minh sau sửa, không khẳng định đã tái hiện mọi lỗi trước sửa.

|ID|Mức|Hiện tượng hoặc rủi ro|Thay đổi|Kiểm tra|Giới hạn|
|---|---|---|---|---|---|
|01|P1|JWT hợp lệ chưa bắt buộc thuộc nhóm admin|admin_api đọc claims, SAM giới hạn cấp tài khoản|T15|Cần cập nhật nhóm trước khi deploy|
|02|P1|GSI3 cũ có thể đặt lại DONE hoặc trừ lỗi hai lần|_reset_for_retry kiểm tra trạng thái và lease tại bảng gốc, cập nhật hai bộ đếm cùng giao dịch|T07, T18|Còn khoảng trống giữa bảng và queue|
|03|P1|Gửi thiếu tin vẫn trả thành công|503 và cho phép gửi lại PENDING, log khi lỗi chốt lô rồi phát lại|T19, T14|Chưa gây lỗi chốt lô trên AWS|
|04|P1|Phản hồi nhập tay FAILED bị ẩn khỏi tháng|Ghi cả GSI2, dọn errorCode khi thành công, không khẳng định lưu nếu lỗi ghi|T01, T20|Không backfill dữ liệu cũ|
|05|P2|Null, rating lẻ, chuỗi false, limit và cursor sai|Kiểm tra kiểu và ngày trước khi ghi|T16|T22 giới hạn mã và tên sản phẩm|
|06|P1|Header rỗng, dư cột và inf có thể làm parser dừng hoặc báo sai|Bắt csv.Error, tách lỗi dòng và tệp, kiểm tra khóa S3, chốt lô có lỗi|T05, T06, T12, T17, U3|Định dạng ngày quy định YYYY-MM-DD|
|07|P2|Kết quả tìm cũ, bỏ cờ vẫn còn dòng, khung ngày dư một, ảnh biểu đồ dở|Định danh request, nạp lại, trừ range - 1, tắt animation biểu đồ|U4, U5|Chưa đo trên thiết bị di động|
|08|P1|Tin hỏng bị bỏ hoặc lỗi một tin làm hỏng cả lượt xử lý|Trả mã từng tin lỗi, chốt lô theo liên kết trong bảng|T26|Chưa kiểm tra redrive thật|
|09|P1|Đọc lại tệp đã thay nội dung và ghi đè trạng thái lô|Kiểm tra ETag, ghi có điều kiện, chốt lô toàn dòng lỗi|T22–T24|Cần kiểm tra quyền S3|
|10|P2|Gom lô thử lại trong RAM và chỉ xem lịch sử trang đầu|Phân trang theo trạng thái, gửi SQS từng nhóm tối đa 10|T25|Đo thêm thời gian AWS|
|11|P2|Trang rỗng sau lọc, chuỗi ngày bị cắt và gom hết từ khóa|Đọc tiếp có giới hạn, lấy top 20 qua nhiều trang và lưu người đổi cờ gần nhất|T27–T29|Chi phí đọc theo số trang|
|12|P2|Phiên thiếu quyền vẫn ở màn hình quản trị|Xóa phiên và hiển thị lý do|U6|Dùng claims mẫu|
|13|P1|Từ vựng sản phẩm và câu mỉa mai dễ bị hiểu sai|Tách vế, bổ sung tín hiệu hỏng hóc và cờ nghi mỉa mai|T21, E1|Còn sai 18/40 câu khó|
