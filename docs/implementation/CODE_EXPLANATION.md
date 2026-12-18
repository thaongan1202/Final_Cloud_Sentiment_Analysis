# Đọc mã theo tình huống

1. Mở common/http_utils.py. Trình trang trí admin_api đứng trước ba lambda_handler. Một yêu cầu có thể qua xác thực JWT nhưng thiếu quyền. T15 cố tình truyền cả administrator vì so khớp chuỗi con sẽ cấp nhầm quyền. Tại AWS phải kiểm tra định dạng nhóm thật và làm mới token.
2. Trong api_imports/app.py, GSI3 chỉ cung cấp ứng viên. Giả sử A thấy FAILED, B đã hoàn tất trước A. Điều kiện #st = :old phải thất bại tại thời điểm ghi. Xem T18. Với FAILED thật, cùng giao dịch phải đổi REV, giảm STATS và giảm IMP. Nếu IMP thiếu, toàn bộ bị hủy. SQS không thuộc giao dịch, vì thế T19 thử gửi lại.
3. Trong db.py, so sánh khóa của nhánh allow_new_put, nhánh retry và mark_review_failed. GSI2 cần cả hai thuộc tính khóa để tìm lại lỗi theo tháng. GSI1 cần nhãn nên lỗi chưa có nhãn sẽ không xuất hiện khi lọc cảm xúc.
4. Phân biệt dòng không hợp lệ với dòng phân tích thất bại. invalidRows không đi vào validRows. Khi chốt, so đúng processed + failed = validRows, đọc nhất quán rồi đặt điều kiện khi ghi. Nếu chốt lỗi, worker ném lại để batch có cơ hội chạy lại. Các REV đã DONE sẽ bị bỏ qua.
5. Trong Reviews.jsx, requestId chỉ cho phản hồi mới nhất thay đổi danh sách. Bỏ cờ khi đang lọc phải truy vấn lại. Để đổi điều kiện đánh dấu tự động, sửa compute_needs_review và chạy T11. Không sửa số liệu mock để thay cho kết quả backend.
