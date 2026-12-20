# 35 câu hỏi phản biện

|STT|Câu hỏi|Trả lời ngắn|Giải thích sâu và điểm cần chứng minh|
|---|---|---|---|
|1|Vì sao đề tài này là ứng dụng Cloud?|Hạ tầng xử lý dựa trên dịch vụ AWS.|Tệp đi vào S3, sự kiện khởi động parser, SQS tách thời điểm xử lý, Lambda và DynamoDB giữ trạng thái. Đây là kiến trúc Cloud trong SAM. Không dùng câu này để khẳng định đã triển khai.|
|2|Nếu bỏ AWS có chạy được không?|NLP và giao diện mẫu chạy độc lập.|Muốn giữ đủ chức năng phải thay nguồn sự kiện, đăng nhập, bảng và hàng đợi. Moto chỉ phù hợp để tái lập kiểm thử.|
|3|Lợi ích so với chạy trên laptop là gì?|Tiếp nhận và xử lý không phụ thuộc máy của từng người.|Dịch vụ quản lý lưu trữ, hàng đợi và thực thi theo sự kiện. Đổi lại phải quản lý quyền, chi phí, lỗi từng dịch vụ và độ trễ mạng.|
|4|Tại sao chọn Lambda?|Hai luồng đều có điểm kích hoạt rõ.|API, ObjectCreated và SQS có đặc điểm timeout khác nhau. Parser 120 giây vẫn có nguy cơ hết giờ khi ghi nhiều dòng.|
|5|Đâu là tính năng nâng cao?|Xử lý lô có khả năng nhận lại tin và bảo vệ bộ đếm.|Chỉ ra điều kiện claimId và giao dịch DONE, rồi chạy T14 và T18 để chứng minh tác dụng.|
|6|Vì sao không gọi Comprehend?|EV-01 ghi nhận tài khoản bị từ chối.|ADR-01 ghi nhận hướng thay thế. VADER và YAKE chạy ngay tại Lambda. Cần đối chiếu lại sự đồng ý của GV vì thiếu đề gốc.|
|7|Tại sao Sydney thay cho Singapore?|SAM và ADR-01 chọn ap-southeast-2.|Quyết định gắn với tài khoản nhóm. Không khái quát thành quy tắc cho mọi tài khoản AWS.|
|8|Nếu người dùng tăng mạnh?|Theo dõi 429, backlog, tuổi tin và xung đột ghi.|Gateway cấu hình 25 yêu cầu mỗi giây, burst 50. Nguồn SQS tối đa 5 invocation. Chỉ tăng giới hạn sau khi thử tải và kiểm tra bảng.|
|9|DynamoDB ngừng hoạt động thì sao?|Ghi mới và thống kê đều bị ảnh hưởng.|Nếu không xác nhận lưu lỗi, luồng A trả 503. Với worker, tin chưa được xác nhận có thể được giao lại. Khi phục hồi cần chạy đối soát.|
|10|S3 ngừng hoạt động thì sao?|Lô có thể dừng CREATED.|Luồng phân tích tay vẫn có thể chạy nếu các dịch vụ khác còn tốt. Kiểm tra trạng thái và sự tồn tại của tệp trước khi tạo lô mới.|
|11|Vận hành tốn bao nhiêu?|Chưa đủ dữ liệu để kết luận số tiền.|Đo thời lượng từng Lambda, số lần gọi, kích thước ghi và đọc, dung lượng tệp, log và lưu lượng. Không dùng việc bỏ API NLP trả phí để kết luận toàn bộ miễn phí.|
|12|Bảo vệ thông tin nhạy cảm thế nào?|Dùng JWT, vai trò thực thi, bucket kín và log tối thiểu.|Không đưa khóa vào VITE_*. Log dùng mã tương quan. Văn bản gốc có thể chứa thông tin cá nhân, cần chính sách xóa và hạn chế truy cập.|
|13|401 khác 403 ở đâu?|401 thiếu xác thực, 403 thiếu quyền.|Gateway kiểm tra token. admin_api lấy nhóm từ authorizer context. Thử T15 để phân biệt header thường với claims.|
|14|Tại sao CORS chưa đủ?|CORS là chính sách trình duyệt.|Quyền cần được thực thi ở gateway, handler và IAM. API và bucket có cấu hình origin riêng.|
|15|Vì sao truyền CSV trực tiếp?|Tránh đưa toàn bộ tệp qua API nghiệp vụ.|_handle_create_import cấp form 300 giây với khóa và kích thước giới hạn. Parser vẫn phải kiểm tra nội dung sau khi nhận.|
|16|CSV lỗi khác lỗi NLP ra sao?|Dòng sai không tạo công việc phân tích.|invalidRows là lỗi khi đọc. failed là dòng đã vào quy trình nhưng không hoàn tất. Không cộng invalidRows vào mẫu số validRows.|
|17|Phát lại sự kiện S3 có tạo hai bản ghi không?|Không với cùng mã lô và số dòng.|_put_pending_idempotent dùng điều kiện chưa tồn tại. Tin vẫn có thể trùng nên worker phải kiểm tra trạng thái riêng.|
|18|Gửi cùng tệp hai lần thì sao?|Có thể đếm hai lần nếu tạo hai mã lô.|Ranh giới chống trùng là importId và số dòng. Muốn nhận diện tệp giống nhau cần thêm quy tắc nghiệp vụ và dấu vân tay nội dung.|
|19|Lease giải quyết vấn đề gì?|Cho phép tiếp quản công việc bị bỏ dở.|Hết 120 giây worker mới có thể nhận lại nếu trạng thái vẫn PROCESSING. Giao dịch yêu cầu claimId để loại kết quả của worker cũ.|
|20|Vì sao visibility 180 giây?|Dài hơn timeout worker và lease.|Worker tối đa 30 giây. Khi tin hiện lại, lease cũ thường đã hết. Cần đo cả thời gian chờ và cơ chế thử lại.|
|21|Mọi lỗi lần thứ ba có vào DLQ không?|Không.|Nếu worker ghi FAILED rồi xác nhận, tin dừng tại đó. DLQ phụ thuộc việc tin tiếp tục bị giao thất bại. Xem nhánh receive_count.|
|22|Vì sao dùng ReportBatchItemFailures?|Trả lại đúng mã các tin lỗi tạm thời.|Các tin còn lại có thể được xác nhận. Nếu cả invocation ném lỗi lúc chốt lô, có thể phải nhận lại cả batch. DONE được bỏ qua.|
|23|Tại sao dùng giao dịch?|Để kết quả và tổng thay đổi cùng nhau.|Một giao dịch DONE ghi REV, bộ đếm ngày, toàn cục, lô nếu có và các cụm. SQS không nằm trong giao dịch đó.|
|24|Vì sao không tin hoàn toàn GSI3?|Chỉ mục có thể chậm hơn bảng gốc.|T18 đưa ứng viên FAILED trong khi bản gốc đã DONE. Điều kiện trước ghi giữ nguyên DONE và tránh trừ số lỗi lần hai.|
|25|Chia 10 shard có loại mọi điểm nóng?|Không.|CRC32 chia ra nhiều SK trên cùng PK. Mục lô và mục ngày vẫn được ghi chung. Đo conflict trước khi đổi thiết kế.|
|26|Vì sao tìm thấy trang rỗng mà vẫn tải thêm?|Bộ lọc tác động sau khi đọc trang.|Giữ LastEvaluatedKey thành cursor. Không kết luận hết kết quả khi items rỗng mà còn cursor.|
|27|Tại sao dữ liệu 2023 không hiện tháng này?|Lọc theo ngày của phản hồi.|created_at quyết định reviewDate trong CSV. Chọn đúng tháng. Đường nhập tay không gửi ngày thì dùng ngày UTC.|
|28|Công thức hài lòng là gì?|Số tích cực chia số DONE.|Mẫu thử là 3/11. Khi tổng bằng 0, API trả 0. Chỉ báo cần chú ý là 8/11, khác danh sách gắn cờ.|
|29|MIXED khác NEUTRAL thế nào?|Hai chiều mạnh so với tín hiệu yếu.|MIXED được xét trước với ngưỡng 0,14 và tỷ lệ 0,45. NEUTRAL chỉ xuất hiện khi không hỗn hợp và compound nằm giữa hai ngưỡng.|
|30|YAKE cho biết khách ghét điều gì không?|Chỉ xác định cụm nổi bật.|Nhãn thuộc toàn câu. Một nhận xét chê pin nhưng khen màn hình có thể đưa cả hai cụm vào cùng nhóm.|
|31|Điểm hiển thị có phải xác suất đúng?|Chưa được hiệu chỉnh.|Phân bố bốn điểm do nhóm biến đổi từ VADER. 55% là kết quả so với gold của tập khó, không phải độ tin cậy của một câu.|
|32|Tại sao chưa công bố kết quả 350 câu?|Thiếu nhãn chuẩn.|Bản annotator1 có 350 nhãn, chưa có người thứ hai. Cần gán độc lập, đo kappa, xử lý bất đồng rồi mới đánh giá.|
|33|29 test pass có đủ chứng minh vận hành AWS?|Chưa đủ.|Moto xác nhận logic, không kiểm tra quyền IAM, độ trễ thật, form ký, mapping hoặc redrive thực. Đưa ra kế hoạch C1–C3.|
|34|Nếu dashboard sai thì kiểm tra ở đâu?|So số liệu với phản hồi gốc khi tải đã ổn định.|reconcile_stats.py đếm lại REV và so STATS#GLOBAL. Script không sửa dữ liệu và chưa đối soát từng ngày hay từng cụm.|
|35|Có CI/CD hoàn chỉnh chưa?|Chỉ có chỉ dẫn build Amplify và SAM.|amplify.yml định nghĩa npm ci và build. Lịch sử Git không thay thế bằng chứng job đã chạy. Backend vẫn cần duyệt change set.|
