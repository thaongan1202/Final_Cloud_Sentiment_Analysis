# Bài luyện sửa trực tiếp

Dùng bản sao tạm của source, chạy pytest trước và sau từng bài. Không thử trên AWS đang chạy. Giải thích điều kiện ban đầu, viết kiểm tra thất bại trước, sửa nhỏ nhất rồi chạy lại.

1. M1. Thêm ca từ chối nhóm superadmin vào test_admin_only. Chứng minh so khớp cả tên nhóm. Thêm nhóm chỉ được đọc là bài mở rộng, cần tách GET và thao tác ghi.
2. M2. Thay min_chars từ 12 lên 15 trong compute_needs_review. Thử câu 14 và 15 ký tự với điểm cao và ba sao. Chỉ câu ngắn hơn ngưỡng có VERY_SHORT_TEXT.
3. M2. Tạo fixture có pos=0,14, neg=0,14 và compound bằng 0. Phải xét MIXED trước NEUTRAL. Hạ một giá trị xuống 0,13 và dự đoán kết quả trước khi chạy.
4. M3. Giới hạn parse_csv_bytes ở 2 dòng trong test, gửi 3 dòng. Kiểm tra MAX_ROWS_EXCEEDED và không tạo công việc một phần. Thử lại với hàng trống.
5. M3. Giả lập hai ứng viên FAILED cùng khóa. Gọi _reset_for_retry hai lần, kiểm tra failed chỉ giảm một. Kiểm tra cả IMP lẫn STATS#GLOBAL.
6. M4. Đổi top 20 thành top 5 ở _handle_keyphrases, Dashboard.jsx và nhãn. Tạo sáu cụm có hai cụm đồng hạng. Thử thứ tự phụ theo SK.
7. M4. Thêm lựa chọn 14 ngày. Quan sát from và to qua fixture, tính đủ hai đầu mút. Chỉ biểu đồ ngày thay đổi, tổng không đổi.
8. Cả nhóm. Mô phỏng API trả 503 khi queue gửi thiếu. Chỉ thông báo QUEUE_RETRY_NEEDED, giải thích vì sao cần giữ PENDING và thử lại. Không xóa điều kiện giao dịch.
