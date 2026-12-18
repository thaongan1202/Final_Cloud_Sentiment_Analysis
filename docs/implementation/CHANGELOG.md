# Thay đổi cục bộ

Đối chiếu nguyên nhân, giải pháp, tác động và ca sau sửa theo mã BUG_REPORT. Tất cả ca dẫn chiếu trong cột kiểm tra đạt trong phạm vi local.

|Tệp|Lỗi liên quan|Ảnh hưởng và kiểm tra|
|---|---|---|
|backend/functions/api_dashboard/app.py|01|Bảo vệ ba tuyến đọc • T15|
|backend/functions/api_imports/app.py|01,02,03,05|Thử lại và gửi SQS • T07, T18, T19|
|backend/functions/api_reviews/app.py|01,04,05|Lọc và retry • T01, T16, T20|
|backend/functions/csv_parser/app.py|06|Nhập tệp • T05, T06, T17|
|backend/functions/sentiment_worker/app.py|03|Không nuốt lỗi chốt lô • T14 đường thường|
|backend/layers/common/common/db.py|04,06|Trạng thái và khóa tháng • T01, T14, T20|
|backend/layers/common/common/http_utils.py|01,05|Guard chung • T15, T16|
|backend/layers/common/common/text_utils.py|05,06|Ràng buộc ngôn ngữ và ngày • T16, T17|
|backend/template.yaml|01|Chỉ sửa template • SAM lint/build|
|backend/tests/conftest.py|01|Fixture claims • T01–T20|
|backend/tests/test_api_reviews_fixes.py|01|Context hợp lệ • T01|
|backend/tests/test_m3_fixes.py|01|Context hợp lệ • T07, T08|
|backend/tests/test_pipeline_e2e.py|01|Context hợp lệ • T13, T14|
|frontend/src/labels.js|03,05,06|Thông báo lỗi • U3|
|frontend/src/pages/Dashboard.jsx|07|Biểu đồ • U5|
|frontend/src/pages/Imports.jsx|03,06|Tệp rỗng và retry • U3|
|frontend/src/pages/Reviews.jsx|07|Lọc và bỏ cờ • U4|
|backend/tests/test_regression.py|01–06|Sáu ca mới • T15–T20|
|backend/tests/capture_ui.py|06,07|Chrome với Moto • U1–U5|
|backend/layers/common/common/analyzer.py|13|Điểm theo mệnh đề và từ điển sản phẩm • T21, E1|
|frontend/src/App.jsx và frontend/src/api.js|10,12|Phân trang, hết phiên và quyền, tải riêng biểu đồ • U6, BUILD|
|backend/tests/test_resilience.py|08–13|Chín ca bổ sung • T21–T29|

### Đợt sửa bổ sung

- Trong backend/functions, api_imports xử lý trang lịch sử và gửi lại theo trạng thái. csv_parser khóa ETag và kiểm tra tiêu đề. sentiment_worker cô lập từng tin, api_reviews kiểm tra ngày và ghi lần chỉnh cờ cuối, api_dashboard đọc đủ các trang và giữ 20 cụm từ.
- Trong backend/layers/common/common, db đọc nhất quán sau khi nhận việc không thành công, http_utils kiểm tra con trỏ, text_utils kiểm tra mã sản phẩm và cờ mỉa mai.
- Trong frontend/src, labels.js bổ sung thông báo. Imports.jsx ngăn truy vấn theo dõi chồng nhau và chuyển trang. Reviews.jsx phân biệt trang trống còn dữ liệu với hết kết quả. Dashboard.jsx bỏ kết quả cũ.
- backend/tests/capture_ui.py kiểm tra cả phản hồi 401 và 403 trên Chrome. eval/results lưu lại phép đo bốn lớp và danh sách lỗi.
