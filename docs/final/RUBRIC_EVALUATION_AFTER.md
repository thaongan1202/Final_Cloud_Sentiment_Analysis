# Nhóm 10 • Căn cứ tự đánh giá trước khi thử AWS

|Phần I|Trước|Hiện tại|Khoảng cách đến điểm tối đa|Bằng chứng có thể bổ sung|
|---|---|---|---|---|
|Báo cáo Word|0,1|0,8/1|0,2|Hoàn thiện tên khoa nếu yêu cầu, thêm hình đã che thông tin của stack, tệp, lô và dashboard cùng lần chạy. Cập nhật chương 4–6.|
|Kiến trúc|0,8|0,8/1|0,2|A1, A2, A7 trên môi trường AWS. Đối chiếu phiên bản triển khai với bộ mã vừa kiểm tra. SAM build chỉ xác minh gói.|
|Chức năng cơ bản và nâng cao|1,9|2,3/3|0,7|A2–A6, A8 và A9. Còn thiếu bằng chứng end-to-end, giao lại tin, tải và đánh giá dữ liệu độc lập.|
|Tổng|2,8|3,9/5|1,1|Ước lượng nội bộ, chưa có quy tắc quy đổi điểm của từng ca. Phần II do giảng viên chấm.|

## Năm tỷ lệ ở bảng tiến độ

|Tính năng|Ước tính hiện tại|Cần kiểm tra thêm|
|---|---|---|
|Đăng nhập và quyền|60%|A2. Phiên Cognito thật, quyền admin, yêu cầu ngoài quyền và đăng xuất.|
|Phân tích và trích cụm|85%|A3–A4 kiểm tra đầu ra. A9 kiểm tra chất lượng. 22/40 là kết quả trên một tập khó riêng.|
|Nhập CSV|80%|A4–A5. Xác minh trình duyệt gửi được CSV đến S3, có xử lý dữ liệu sai và trạng thái cuối đúng.|
|Hàng đợi và thử lại|80%|A7–A8. Kiểm tra xử lý bất đồng bộ, tính nhất quán, lỗi và tải trong giới hạn được duyệt.|
|Thống kê và lọc|90%|A6. So biến động tổng, nhãn, khoảng ngày và cờ trong cùng phiên.|

[Phiếu A1–A9 và ba tệp mẫu](../testing/group10/KiemThu_Nhom10.html) tách riêng minh chứng Cloud với dữ liệu local. Chỉ cập nhật từng hạng mục có kết quả tương ứng. Tỷ lệ đóng góp cá nhân 100% không quyết định tỷ lệ tính năng hoặc điểm số.

Đợt sửa mới đạt 29/29 ca, có thêm bằng chứng U6 về xử lý phiên và T21–T29 về đầu vào, hàng đợi, truy vấn và mô hình. Giữ ước lượng hiện tại vì chưa có kết quả AWS hoặc nhãn chuẩn độc lập trên 350 câu. Tỷ lệ chức năng là nhận định tiến độ, không phải tỷ lệ số dòng mã đúng hay tỷ lệ ca pytest đạt.
