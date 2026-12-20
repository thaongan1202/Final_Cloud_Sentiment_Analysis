# Phần còn lại sau khi kiểm thử mã Nhóm 10

1. **AWS.** Chưa có phiên để đối chiếu stack và phiên bản triển khai. Dùng [phiếu A1–A9](../testing/group10/KiemThu_Nhom10.html) cho Cognito, IAM, URL, CORS, form S3, sự kiện, thời gian chờ, DLQ và cảnh báo. Không có thay đổi trên tài khoản.
2. **Chất lượng nhãn.** Đúng 22/40 trên tập khó, 2/8 câu mỉa mai. Sáu phản hồi tiêu cực bị gán tích cực. Cần người thứ hai gán nhãn độc lập, phân xử bất đồng trên 350 câu và so với nhãn chuẩn. Dùng cờ để rà soát thủ công.
3. **Độ bền.** Ghi bảng và gửi hàng đợi là hai thao tác. Lô treo có thể cần gửi lại. Một yêu cầu thử lại đọc tối đa 10 dòng mỗi trạng thái và phản hồi có thể có nextCursor. Cần thử lỗi thật, thử đồng thời và đo tải đến khi lô chốt. Tệp cùng nội dung đưa vào hai mã lô khác nhau vẫn được tính riêng.
4. **Quy mô và vận hành.** Tìm chuỗi đọc tối đa tám trang mỗi yêu cầu. Top 20 giới hạn RAM nhưng vẫn phải đọc các trang theo nhãn. Chưa kiểm thử phục hồi theo thời điểm, dọn lô bỏ dở, tải trên di động hay nâng Recharts lên phiên bản chính mới. Chỉ lưu lần đổi cờ gần nhất.
