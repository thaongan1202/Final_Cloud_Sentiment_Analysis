# Cập nhật các mục thuộc M2 theo ADR-01 (thay Comprehend bằng VADER + YAKE)

> Bản nháp cho nhóm đưa vào báo cáo. Mọi con số đánh dấu **[CẦN ĐO]** phải được thay bằng kết quả thật từ `eval/results/` hoặc CloudWatch trước khi nộp. Không điền số ước đoán.

## 8.2 Đánh giá phương án phân tích cảm xúc nội bộ (VADER + YAKE) trên văn bản tiếng Anh

| Tiêu chí | Đánh giá |
|---|---|
| Lý do chọn | Tài khoản Free Plan bị SCP chặn `comprehend:DetectSentiment` và `DetectKeyPhrases` (EV-01). Giảng viên xác nhận Comprehend chỉ là gợi ý và cho phép phương án miễn phí (ADR-01). |
| Tính khả thi | Cao. VADER và YAKE là thư viện Python thuần, chạy trong Lambda Layer `common`, không cần gọi dịch vụ ngoài, kích thước Layer đo thử khoảng 95 MB giải nén (giới hạn Lambda 250 MB). Cần build lại bản Linux đúng runtime khi deploy (`sam build --use-container`). |
| Chi phí AI | 0 USD. Không còn phép tính theo đơn vị 100 ký tự. |
| Độ trễ | Đo thử trên máy phát triển khoảng 6 ms mỗi review (không phải số trên Lambda). Số trên Lambda: **[CẦN ĐO]** từ Logs Insights (`durationMs` theo `stage`). |
| Độ chính xác | **[CẦN ĐO]** trên `test_350.csv` (4 lớp và 3 lớp, kappa, khoảng tin cậy). |
| Đánh đổi | Mô hình dựa trên từ điển và quy tắc nên kém Transformer ở mỉa mai, phủ định phức tạp và ngữ cảnh. Ngược lại, không có rate limit, không phụ thuộc quyền tài khoản, kết quả lặp lại được. |

Bảng giới hạn đã biết (kèm số đo thử trên bộ 40 ca khó do nhóm tự viết `eval/hard_cases_40.csv`, chỉ để phân tích lỗi, không dùng để chỉnh tham số):

| Hiện tượng | Rủi ro | Cách xử lý trong thiết kế | Kết quả thử trên ca khó |
|---|---|---|---|
| Mỉa mai | Nhãn ngược với ý thật | Giữ văn bản gốc, cờ `needsReview`, nêu thẳng trong báo cáo | 0/8 đúng |
| Phủ định | Hiểu sai "not bad", "can't complain" | Đo và phân loại lỗi | 5/8 đúng |
| Vừa khen vừa chê | Điểm phân tán | Giữ nhãn MIXED, đưa vào hàng đợi cần kiểm tra | 4/8 đúng |
| Văn bản rất ngắn | Ít ngữ cảnh | Quy tắc `VERY_SHORT_TEXT` | 3/6 đúng |
| Viết tắt, lóng, lỗi chính tả | Từ không có trong từ điển | Không tự sửa chính tả, đo và phân loại lỗi | 3/6 đúng |
| Đầu vào không phải tiếng Anh | Kết quả không đáng tin | Từ chối khi `language` khác `en`, gắn cờ `SUSPECTED_NON_ENGLISH` | không đo |

Lưu ý khi đọc bảng: bộ 40 ca do nhóm viết có chủ đích là khó, nên con số thấp ở đây **không** đại diện cho độ chính xác trên dữ liệu thật.

Từ khóa (YAKE): trích cụm danh từ tiếng Anh, đổi điểm YAKE (nhỏ là tốt) sang thang tin cậy `1 / (1 + 10·score)`, chuẩn hóa theo mục 7.7. Từ khóa vẫn được gán theo nhãn của cả review nên một cụm trong review tiêu cực chưa chắc là cụm tiêu cực.

## 8.5 Hành vi khi bước phân tích lỗi (thay cho "dự phòng khi Comprehend lỗi")

Vì không còn gọi dịch vụ AI bên ngoài, các tình huống throttling, AccessDenied và hết hạn mức của Comprehend **không còn áp dụng**. Các lỗi còn lại và cách xử lý (đã có trong `sentiment_worker`):

| Tình huống | Hành vi | Điều không làm |
|---|---|---|
| Văn bản không hợp lệ (rỗng, quá 1.000 ký tự, ngôn ngữ khác `en`) | Ghi `FAILED` kèm `errorCode`, xóa message | Không retry vô ích |
| Lỗi tạm thời của DynamoDB (throttle, xung đột transaction) | Trả message qua `batchItemFailures`, SQS giao lại; ở lần nhận thứ 3 thì ghi `FAILED` | Không retry vô hạn |
| Lỗi bất ngờ trong thư viện NLP | Như trên, ghi `errorCode` là tên ngoại lệ | Không tự bịa nhãn |
| Worker bị kill hoặc timeout | Lease hết hạn thì review được claim lại; message quá 3 lần vào DLQ, có cảnh báo SNS | Không để mất dữ liệu |
| Cần tạm dừng worker | Tắt Event Source Mapping (`Enabled=false`) hoặc `ReservedConcurrentExecutions=0`. (`MaximumConcurrency` chỉ nhận giá trị từ 2 đến 1000) | Không đặt đồng thời về 0 |
| Sự cố khi demo | Dùng dữ liệu đã phân tích sẵn, video quay trước, ghi rõ dữ liệu nào chạy trực tiếp | Không dùng nhãn giả |

## 11.5 Chi phí và độ trễ sau khi bỏ Comprehend

- Chi phí AI: **0 USD** (VADER + YAKE chạy trong Lambda). Không còn công thức `review × 2 API × đơn vị × đơn giá`.
- Chi phí còn lại đến từ Lambda, DynamoDB, SQS, API Gateway, CloudWatch Logs. Các giá này chưa được kiểm chứng nên **[CẦN ĐO]** bằng Cost Explorer sau 24-48 giờ hoặc AWS Pricing Calculator.
- Giao thức đo (rút gọn): chạy `demo_large_5000.csv` một lần, ghi ngày giờ; lấy `durationMs` theo `stage` từ Logs Insights; so sánh tổng thời gian xử lý file với dự đoán; lưu bằng chứng `EV-xx`.
- Lưu ý: Lambda tính tiền theo thời gian chạy, nên chi phí tăng theo thời gian xử lý mỗi review thay vì theo số ký tự.

## Quy trình đánh giá (tóm tắt để đưa vào 8.4)

1. Hai người gán nhãn độc lập bằng `python3 eval/label_helper.py eval/calibration_100.csv --annotator 1` (và `--annotator 2`).
2. `--finalize` copy nhãn đồng thuận vào `gold_label` và liệt kê dòng bất đồng cho người thứ ba chốt.
3. `python3 eval/evaluate.py --kappa eval/calibration_100.csv` để lấy kappa.
4. Chỉ hiệu chỉnh ngưỡng trên calibration: `python3 eval/evaluate.py eval/calibration_100.csv --out eval/results`.
5. Khi đã khóa tham số, chạy **một lần** `python3 eval/evaluate.py eval/test_350.csv --out eval/results` cho báo cáo cuối.
6. Chạy `python3 eval/evaluate.py eval/hard_cases_40.csv --out eval/results --by-category` cho phần phân tích lỗi.
7. Mở `eval/results/*_errors.csv`, điền cột `error_cause_manual` (mỉa mai, phủ định, văn bản ngắn, lóng, nhãn vàng mơ hồ...) rồi thống kê nguyên nhân.
