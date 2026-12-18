# Kết quả kiểm thử ngày 18/12/2026

**Bộ pytest đạt 29/29 trên mã nguồn và bản giải nén.** Ma trận [TEST_CASES](TEST_CASES.md) gồm 42 dòng, trong đó 38 đạt, một bị chặn và ba chưa chạy. Có 29 hàm pytest, sáu bước trong một phiên Chrome, hai phép đo và một bước build.

|Phạm vi|Kết quả quan sát|Minh chứng|
|---|---|---|
|Python 3.13.7|14 ca ban đầu, 6 ca hồi quy và 9 ca bổ sung đều đạt|[pytest.txt](../evidence/testing/pytest.txt)|
|Chrome, React, Python và Moto|Đăng nhập mẫu, nhập tay, nhập CSV, lọc và đổi cờ, hiển thị tổng, xử lý 401 và 403|[browser.txt](../evidence/testing/browser.txt)|
|Tổng hợp|11 phản hồi gồm 3 tích cực, 5 tiêu cực, 0 trung tính, 3 hỗn hợp. Tỷ lệ tích cực 27,3%, cần chú ý 72,7%|[summary.json](../evidence/api/summary.json)|
|Tệp của nhóm|Một câu và ba tệp cho tổng tăng 6. Phát lại hai lần không tăng tổng|[group10-moto.txt](../evidence/testing/group10-moto.txt)|
|Đọc tệp trong RAM|5.000 dòng, 1.139.647 byte, 0,0575 giây trong một lần đo riêng parser|[parser.txt](../evidence/testing/parser.txt)|
|Bản giải nén|compileall, pytest, npm ci, Vite build, SAM lint và SAM build đạt. Tệp JS chính 279,18 kB và Dashboard 403,41 kB. npm cảnh báo Recharts 2.12.7 đã cũ.|[rebuild.txt](../evidence/deployment/rebuild.txt)|

### Phân tích cảm xúc

[Ma trận nhầm lẫn và các nhóm câu](../evidence/testing/hard_cases_40_report.md) ghi nhận 22/40 câu khó đúng, tăng từ 18/40. Macro-F1 tăng từ 0,4733 lên 0,5524. Sáu trong 15 câu tiêu cực bị dự đoán tích cực. Chỉ 2/8 câu mỉa mai được phân loại đúng. Đây là tập chẩn đoán đã dùng để xem lỗi trong quá trình sửa. Cần bộ nhãn chuẩn độc lập để đánh giá khả năng áp dụng cho dữ liệu mới.

Trên 100 câu hiệu chỉnh, số kết quả trùng người gán nhãn thứ nhất tăng từ 51 lên 56. Trên 350 câu, số trùng tăng từ 181 lên 196. Hai tập chưa có nhãn chuẩn. So sánh bằng cách lấy sentiment từ analyze_text(text) đối chiếu trực tiếp với annotator1_label, không dùng số sao, không sửa dữ liệu. Xem [bảng đếm](../evidence/testing/nlp_comparison.csv).

### Ngoài phạm vi đã chạy

C1 thiếu phiên AWS. C2, C3 và vấn đáp chưa chạy. Phiên Playwright dùng danh tính mẫu, xử lý HTTP bằng các Lambda cục bộ và mô phỏng S3, SQS, DynamoDB. Không xác nhận Cognito, quyền IAM, chính sách form, sự kiện hoặc cảnh báo thật. Xem [phiếu thử riêng](group10/KiemThu_Nhom10.html).
