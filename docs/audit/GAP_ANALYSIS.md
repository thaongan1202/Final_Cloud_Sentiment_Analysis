# Đối chiếu trước sửa • 7328f82

GV theo bản thuật lại §1, chưa có đề gốc. M và S theo §3 cùng ADR-01. W theo mẫu Word. Mã T/U/C tham chiếu TEST_CASES kể cả ca dự kiến. Mức hoàn thành mô tả phạm vi đã chứng minh. Xem CHANGELOG và FINAL_AUDIT cho kết quả sau sửa.

|Requirement ID|Yêu cầu|Nguồn yêu cầu|Trạng thái|Mức độ hoàn thành|File code|Class|Function|Test case|Minh chứng|Vấn đề còn tồn tại|Phương án xử lý|Độ ưu tiên|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|GV1|Nhập và tải bình luận|GV §1|PARTIAL|Một phần|backend/functions/api_reviews/app.py|Hàm mô-đun|_handle_create_review|T13|201 và CSV T14|Chưa thử bucket thật|Thử trên dev|P1|
|GV2|Phân loại và trích cụm|GV §1|PARTIAL|Một phần|backend/layers/common/common/analyzer.py|Hàm mô-đun|analyze_text|T10|18/40 câu khó đúng nhãn|Không dùng Comprehend theo ADR|Xác nhận thay thế|P1|
|GV3|Biểu đồ hài lòng|GV §1|PARTIAL|Một phần|backend/functions/api_dashboard/app.py|Hàm mô-đun|_handle_summary|T13|1/1 tích cực|Cần chạy trình duyệt|Kiểm tra biểu đồ|P1|
|M1|Nhập một câu|Nhóm §3|PARTIAL|Một phần|backend/functions/api_reviews/app.py|Hàm mô-đun|_handle_create_review|T13|DONE|Ép null thành chuỗi|Kiểm tra kiểu|P1|
|M2|Upload CSV|Nhóm §3|PARTIAL|Một phần|backend/functions/api_imports/app.py|Hàm mô-đun|_handle_create_import|T14|Có form ký|Chưa thử CORS|Thử POST thật|P1|
|M3|Bốn nhãn|Nhóm §3|VERIFIED|Local|backend/layers/common/common/analyzer.py|Hàm mô-đun|classify_vader_scores|T10|Đạt ca đơn vị|Mỉa mai|Gán nhãn kép|P2|
|M4|Cụm từ|Nhóm §3|PARTIAL|Một phần|backend/layers/common/common/analyzer.py|Hàm mô-đun|extract_keyphrases|T08|Khử trùng|Chưa đo chất lượng cụm|Đánh giá thủ công|P2|
|M5|Lưu review|Nhóm §3|VERIFIED|Local|backend/layers/common/common/db.py|Hàm mô-đun|commit_done_review_transaction|T14|Không đếm đôi|Chỉ Moto|Đối soát dev|P1|
|M6|KPI|Nhóm §3|PARTIAL|Một phần|backend/functions/api_dashboard/app.py|Hàm mô-đun|_handle_summary|T13|Tỷ lệ 1|Chưa có ảnh|Chụp UI|P1|
|M7|Theo dõi lô|Nhóm §3|PARTIAL|Một phần|backend/functions/api_imports/app.py|Hàm mô-đun|_handle_get_import|T14|2/2|Đọc cuối có thể cũ|Đọc nhất quán|P1|
|M8|Lỗi review|Nhóm §3|PARTIAL|Một phần|backend/layers/common/common/db.py|Hàm mô-đun|mark_review_failed|T01|FAILED được đếm|Thiếu GSI2|Bổ sung khóa|P1|
|S1|Lọc nhãn|Nhóm §3|UNVERIFIED|Chưa đo|backend/functions/api_reviews/app.py|Hàm mô-đun|_handle_list_reviews|U4|GSI1|Chưa thử UI|Test tích hợp|P2|
|S2|Tìm và phân trang|Nhóm §3|UNVERIFIED|Chưa đo|backend/functions/api_reviews/app.py|Hàm mô-đun|_handle_list_reviews|U4|contains|Có thể có trang rỗng|Kiểm tra cursor|P2|
|S3|Thống kê ngày|Nhóm §3|PARTIAL|Một phần|backend/functions/api_dashboard/app.py|Hàm mô-đun|_handle_timeseries|U5|STATS#DAY|Khoảng dư 1 ngày|Sửa mốc bắt đầu|P2|
|S4|Top cụm|Nhóm §3|PARTIAL|Một phần|backend/functions/api_dashboard/app.py|Hàm mô-đun|_handle_keyphrases|T08|count=1|Đọc hết tập|Đo tải|P2|
|S5|Gắn cờ|Nhóm §3|BROKEN|Có lỗi|backend/functions/api_reviews/app.py|Hàm mô-đun|_handle_patch_review|U4|bool chuỗi sai|Sai kiểu|Bắt buộc boolean|P2|
|S6|Retry|Nhóm §3|BROKEN|Có lỗi|backend/functions/api_imports/app.py|Hàm mô-đun|_handle_retry_failed|T07|Đạt luồng thường|Ghi không điều kiện|Giao dịch|P1|
|S8|Queue và DLQ|Nhóm §3|PARTIAL|Một phần|backend/functions/sentiment_worker/app.py|Hàm mô-đun|lambda_handler|T14|Replay không tăng|Chưa thử redrive|Đo dev|P1|
|S9|Quản trị|Nhóm §3|PARTIAL|Một phần|frontend/src/auth.js|Hàm mô-đun|login|C1|Có JWT config|Thiếu kiểm tra nhóm|Chặn ngoài admin|P1|
|W1|Báo cáo Word|Mẫu|MISSING|Thiếu|–|–|–|QA|Nháp M4|Thiếu tổng hợp|Soạn và render|P1|
|W2|Kiến trúc|Mẫu|PARTIAL|Một phần|backend/template.yaml|–|–|BUILD|SAM build|Chưa biết deploy|Đối chiếu stack|P1|
|W3|Chức năng cơ bản và nâng cao|Mẫu|PARTIAL|Một phần|backend/functions/sentiment_worker/app.py|Hàm mô-đun|lambda_handler|T14|14 test gốc|Thiếu thử lỗi|Hồi quy|P1|
|W4|Thuyết trình, demo và sửa trực tiếp|Mẫu|UNVERIFIED|Chưa đo|–|–|–|ORAL|GV chấm|Chưa thi|Tập theo vai|P1|
|BP1|Kiểu đầu vào|Thực hành tốt|BROKEN|Có lỗi|backend/functions/csv_parser/app.py|Hàm mô-đun|parse_csv_bytes|T12|BOM đạt|Cột thừa có thể gây lỗi|Kiểm tra schema|P2|
|OPT|Xuất CSV|Đề xuất|MISSING|Thiếu|–|–|–|–|Chưa có|Tùy chọn|Backlog|P3|
|EC|Đăng ký, hồ sơ, hàng hóa, giỏ, đơn, kho, thanh toán|Đối chiếu|NOT APPLICABLE|–|–|–|–|–|Ngoài phạm vi|–|Không thêm|P3|
