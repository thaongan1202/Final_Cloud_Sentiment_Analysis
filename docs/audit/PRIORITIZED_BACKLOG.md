# Thứ tự xử lý trước sửa

- P0. Không tái hiện lỗi chặn build sau khi cài gói riêng. Giữ nguyên môi trường gốc.
- P1. Ràng buộc quyền admin, sửa retry từ GSI cũ, chống mất cập nhật bộ đếm, xử lý dòng CSV sai và FAILED bị ẩn, báo rõ lỗi khi không lưu được. Kiểm tra Cloud thật khi có phiên và môi trường demo được duyệt.
- P2. Kiểm tra kiểu JSON, ngày, phân trang, trạng thái rỗng, thứ tự phản hồi, thông báo thử lại. Đo tập khó, bổ sung nhãn thứ hai độc lập.
- P3. Export CSV có kiểm soát, so sánh mô hình, phân tích theo sản phẩm, CI cho backend. Chỉ thêm sau khi chốt yêu cầu.
