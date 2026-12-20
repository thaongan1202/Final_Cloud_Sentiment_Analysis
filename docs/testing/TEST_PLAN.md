# Kế hoạch và cách tái lập

Chạy từ gốc dự án theo README của submission/source. Dùng venv riêng Python 3.13.7, boto3 1.45.3, pytest 9.2.0, moto 5.2.7, Playwright 1.66.0, Chrome 159 và Node 22.17.0. Không trỏ biến môi trường hoặc endpoint đến tài khoản thật. Dùng tệp mẫu, không dùng dữ liệu cá nhân.

1. Chạy python -m compileall -q backend eval và python -m pytest backend/tests -v. Đối chiếu T01–T29. Ưu tiên quyền truy cập, tính nguyên tử và tính lặp lại trước khi thử giao diện.
2. Thực hiện BUILD theo README. Tách lỗi tải thư viện khỏi lỗi mã. Chỉ tiếp tục nếu gói Lambda, frontend và các assertion thành công.
3. Chạy script tại SCREENSHOT_INDEX. Xác nhận U1–U6, so tổng với dữ liệu DynamoDB Moto. E1 dùng python eval/evaluate.py eval/hard_cases_40.csv --by-category. E2 gọi parse_csv_bytes với raw_bytes đọc trước, import_id=load, max_rows=10000, max_chars=1000, default_language=en. Đo perf_counter quanh lời gọi.
4. C1–C3 là bước nghiệm thu độc lập. Chỉ thao tác ghi sau khi có môi trường thử và ngân sách được duyệt. Không chấm pass cho trường hợp chưa chạy. Kết quả đúng chức năng không xác nhận độ chính xác ngôn ngữ.
