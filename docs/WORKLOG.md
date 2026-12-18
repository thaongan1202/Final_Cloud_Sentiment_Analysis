# Nhật ký kiểm tra ngày 18/12/2026

1. Trên main tại 7328f82, Git báo hai tệp chưa theo dõi (mẫu Word và ZIP). Giữ nguyên cả hai. Không thấy assignment/ kể cả trong danh mục ZIP. Đọc mẫu, thiết kế 65 trang (trọng tâm §1,3,5–12), README, ADR-01, EV-01 và đối chiếu mã. Phạm vi theo repo là phân tích cảm xúc, UTECommerce là tên dự kiến mâu thuẫn.
2. Đối chiếu bảng rubric 1 + 1 + 3, bỏ qua nghiệp vụ giỏ hàng. Đo trước sửa với Python 3.13.7 tạm do nhiều tệp .venv và node_modules cũ chỉ có trên iCloud. 14/14 pytest, Vite build thành công. Phát hiện lỗi đồng thời và đầu vào.
3. SAM validate cơ bản đạt. SAM build bị chặn tải gói lần đầu, thành công khi có mạng. Đọc trạng thái CloudFormation bị NoCredentials. Không tạo hoặc sửa tài nguyên AWS. Chạy lại hard_cases_40, đúng 18/40.
4. Bổ sung kiểm tra nhóm admin và cấu hình cấp tài khoản trong SAM, kiểm tra đầu vào và giao dịch retry, sửa UI. Chỉ sửa tệp local. Thêm sáu ca hồi quy, giữ toàn bộ assertion cũ.
5. Python 3.13.7 mới đạt 20/20. Lượt chạy song song ban đầu trong .venv 3.12 cũ bị chậm do tệp chưa tải, nạp hai phiên bản conftest trong lúc chỉnh sửa và lỗi import. Không dùng làm baseline. Chrome local cần quyền chạy ngoài sandbox. Phát hiện Playwright bỏ dữ liệu khi dùng đường dẫn file trong multipart bị intercept, dùng buffer của cùng CSV. Câu Terrible quality trong mẫu cho MIXED, kiểm tra NEGATIVE bằng câu Worst.
5 bổ sung. Chạy lại môi trường cũ 3.12 với phiên pytest mới đạt 20/20. SAM và Vite đều build được ở bản sao source đã lọc.
6. Chrome 159 chụp 9 ảnh thật, chỉ nhận diện và hạ tầng AWS là giả lập. Chụp lại biểu đồ sau khi sửa chuyển động để không mất cột. So summary với 11 REV.
7. Xuất 9 sơ đồ nguồn và PNG/SVG. Không có quy trình đặt hàng trong đề nên mô tả luồng phản hồi và worker.
8. Dựng Word và PDF 36 trang, 7 chương, 18 hình, 8 bảng. Đối chiếu 10 URL. Sửa font tiêu đề và vị trí header sau render.
9. Sao chép mẫu, bảo toàn 5 bảng và nội dung cam kết gốc. Phần I dự tính 3,9. Không ký hoặc chấm phần II. Danh sách thông tin thiếu tại report/INFORMATION_NEEDED.md.
10. Tạo kịch bản demo 5/10 phút, hướng dẫn theo vai trò, 35 câu hỏi, 8 bài sửa mã và bảng thông số.
11. Kiểm tra 7 tham chiếu hàm trong mẫu và 12 hàm API trong phụ lục. Đối chiếu TOC, danh mục và PDF. Gói thử 51 tệp giải nén khớp từng byte, build và test lại đạt. Chưa có thông tin tạo ZIP chính thức. Không thay đổi AWS hoặc nộp bài.

Cập nhật 18/12/2026. M1 xác nhận họ tên, MSSV và vai trò của bốn thành viên. Đã cập nhật bìa, bảng 0.1, danh mục bảng, bản sao mẫu giảng viên, bản nháp M4, hướng dẫn vấn đáp và submission. PDF vẫn 36 trang, bản mẫu 3 trang. Chưa được cung cấp tỷ lệ đóng góp và mã nhóm.

Nhóm 10 • 18/12/2026. Theo ảnh đăng ký và thời khóa biểu, cập nhật đề tài, giảng viên, lớp, tên Tô Thủy Tiên, thứ tự thành viên và ZIP. Ghi 100% trên phần việc mỗi người theo chỉ dẫn. Viết ba ý mục 4 và đồng bộ chương 7. Chuyển mọi ghi chú xác nhận sang INFORMATION_NEEDED.md. Đã so ảnh trang, kiểm tra 36 trang báo cáo và 3 trang biểu mẫu. Phần tự chấm giữ 3,9/5 trong lúc chờ kết quả AWS. Phiếu kiểm thử A1–A9 được kiểm tra bằng Chrome với tải CSV và xuất kết quả, không tích hợp gửi dữ liệu. Chạy bổ sung với Moto và 3 CSV mới cho tổng tăng 6, xem evidence/testing/group10-moto.txt. ZIP 51 tệp khớp bản submission, nguồn trùng bản build đã kiểm tra, 20/20 pytest trên bản giải nén. Chưa nộp LMS, chưa ký cam kết và chưa thay đổi AWS.

## Đợt sửa mã bổ sung theo yêu cầu Nhóm 10

- Đã lưu bản trước sửa ngoài thư mục nộp. Sửa phân quyền trên giao diện, phản hồi từng tin SQS, ràng buộc nội dung S3, điều kiện ghi lô, phân trang khi tìm và thử lại, cùng cách chọn 20 cụm từ. Thêm kiểm tra đầu vào và ghi người sửa cờ gần nhất.
- Đã bổ sung từ điển sản phẩm và phân tích mệnh đề cho VADER, giữ nguyên nhãn nguồn. Tập 40 câu đạt 20/40, macro-F1 0,5054. Tập 350 chỉ có một người gán nhãn, số trùng với người đó tăng từ 181 lên 196. Không thay thế nhãn chuẩn bằng số sao.
- Đã chạy 29 ca pytest, bộ tệp tự thử và Chrome với Moto. Đã kiểm tra giao diện xử lý 401/403 và đối chiếu ba phản hồi tích cực trên 11 phản hồi. Chưa dùng AWS thật.

- Sau lần chạy 20/40, phát hiện đổi chỗ điểm khen và chê vẫn có thể vào MIXED. Đã sửa và bổ sung cờ SUSPECTED_IRONY, kiểm tra cả lời khen thật và phủ định lỗi. Kết quả cuối 22/40, macro-F1 0,5524, đúng 2/8 câu mỉa mai. Đã chạy lại Chrome, 29/29 pytest, SAM lint/build và Vite build trên mã tương ứng. Bản ZIP gồm 52 tệp, kiểm tra giải nén và đối chiếu từng byte, mã hàm và PDF. Không ghi AWS, không nộp LMS.
