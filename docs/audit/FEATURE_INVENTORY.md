# Chức năng và dữ liệu

- Quản trị viên đăng nhập, đổi mật khẩu lần đầu, làm mới token, đăng xuất. Không có trang đăng ký, hồ sơ hay tài khoản khách hàng. Người viết đánh giá chỉ xuất hiện trong dữ liệu.
- Phân tích một câu tiếng Anh, rating tùy chọn, bốn nhãn và từ khóa. Kiểm tra language dựa vào khai báo. Điểm số do quy tắc chuẩn hóa, chưa hiệu chỉnh xác suất.
- CSV UTF-8, cột text, giới hạn mặc định 10 MiB, 10.000 dòng và 1.000 ký tự mỗi câu. Theo dõi 3 giây/lần, tối đa 15 phút. Lịch sử trả 20 lô mặc định. Không có WebSocket.
- Bình luận lọc ngày/tháng, nhãn, cờ và chuỗi con, phân trang theo cursor, gắn/bỏ cờ, thử lại. Hàm getReview có API nhưng chưa có trang chi tiết riêng. Cờ không đổi nhãn.
- Dashboard đọc tổng, theo ngày và top 20 cụm từ, làm mới 10 giây/lần. Bộ chọn khoảng chỉ ảnh hưởng biểu đồ ngày. SNS dùng cho vận hành.
- mock.js dựng 40 phản hồi từ 8 mẫu, điểm cố định và đoán nhãn bằng biểu thức chính quy. VITE_USE_MOCK=true bỏ qua upload và Cognito. Không dùng số liệu đó để đo NLP. Mẫu JSON README cũng là minh họa.
- Không có danh mục, kho, giỏ, thanh toán, đơn, CDN tự cấu hình hoặc API bán hàng trong đề §1. Không chấm thiếu các mục này.
