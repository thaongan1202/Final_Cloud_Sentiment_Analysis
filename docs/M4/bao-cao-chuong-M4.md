# Các chương báo cáo do M4 phụ trách (bản nháp)

> Quy tắc (mục 11.6 thiết kế): mọi con số phải trỏ về một bằng chứng `EV-xx` hoặc nguồn rõ ràng. Chỗ ghi **[chưa có]** là số chưa đo – để nguyên, không phỏng đoán. Chỗ `[...]` là thông tin nhóm tự điền.

---

## Chương 1. Giới thiệu và yêu cầu

### 1.1 Đề bài
Giảng viên giao đề tài *Phân tích cảm xúc và phản hồi khách hàng (Sentiment Analysis)* trên AWS, gợi ý các dịch vụ S3, Lambda, Amazon Comprehend và DynamoDB. Nghiệp vụ gồm ba bước:
1. Nhập hoặc tải lên danh sách bình luận của khách hàng.
2. Lambda gọi Comprehend để phân loại cảm xúc (Tích cực / Tiêu cực / Trung tính) và trích từ khóa (Key Phrases).
3. Hiển thị biểu đồ mức độ hài lòng.

Đề bài không có rubric và cho phép nhóm bổ sung chức năng, dịch vụ.

### 1.2 Bối cảnh và quyết định của nhóm
Hệ thống phục vụ quản trị viên một cửa hàng trực tuyến. Bình luận đầu vào bằng **tiếng Anh**, giao diện bằng **tiếng Việt**. Toàn bộ tài nguyên đặt tại **`ap-southeast-2` (Sydney)**.

**Thay đổi so với thiết kế ban đầu (ADR-01, 02/12/2026):** tài khoản AWS Free Plan của nhóm bị Service Control Policy chặn Amazon Comprehend (`AccessDeniedException`, bằng chứng EV-01) và bị cố định region `ap-southeast-2`. Giảng viên xác nhận Comprehend chỉ là gợi ý. Nhóm thay bước gọi Comprehend bằng **NLP chạy ngay trong Lambda Layer**: `vaderSentiment` cho cảm xúc và `yake` cho từ khóa (chi phí AI = 0), giữ nguyên 5 Lambda, luồng A/B và bảng DynamoDB.

Ngoài ba nhãn đề bài nêu, hệ thống hiển thị thêm nhãn **Hỗn hợp (MIXED)** (bình luận có cả điểm tích cực và tiêu cực vượt ngưỡng), và gắn **cờ "cần kiểm tra"** cho bình luận có nhãn hỗn hợp hoặc độ tin cậy thấp.

### 1.3 Ánh xạ nghiệp vụ vào hệ thống
| Bước đề bài | Thành phần hiện thực |
|---|---|
| 1. Nhập / tải bình luận | Form nhập (React) → Lambda `api-reviews`; upload CSV thẳng lên S3 bằng presigned POST |
| 2. Lambda phân tích cảm xúc | `api-reviews` (luồng A, đồng bộ) và `sentiment-worker` (luồng B, qua SQS) chạy VADER + YAKE trong Layer `common` (thay Comprehend theo ADR-01) |
| 2'. Lưu kết quả | DynamoDB (review + bộ đếm tổng hợp) |
| 3. Biểu đồ hài lòng | `api-dashboard` chỉ đọc DynamoDB → React vẽ biểu đồ (không gọi lại AI) |

### 1.4 Giới hạn vận hành
| Tham số | Giá trị | Lý do |
|---|---|---|
| Số dòng tối đa / file CSV | 10.000 (`MAX_ROWS`) | Nâng từ 1.000 theo ADR-01 để xử lý dữ liệu lớn; NLP nội bộ không tốn phí theo lượt |
| Dung lượng file | 10 MB (`MAX_FILE_BYTES`) | Chặn lạm dụng; S3 presigned POST tự từ chối file lớn hơn |
| Độ dài mỗi bình luận | 1.000 ký tự (`MAX_CHARS`) | Giữ thời gian xử lý ngắn, đúng phạm vi bình luận sản phẩm |
| Ngôn ngữ | `en` | Tránh chi phí tự phát hiện ngôn ngữ |
| Người dùng | Một nhóm quản trị (Cognito) | Chỉ quản trị viên được nhập dữ liệu và xem kết quả |

Ngoài phạm vi: OCR, video, chatbot, multi-region, tự huấn luyện mô hình, OpenSearch, QuickSight, WAF.

---

## Chương 6. Frontend

### 6.1 Công nghệ
React 18 + Vite 5, `react-router-dom` (điều hướng), `recharts` (biểu đồ), `amazon-cognito-identity-js` (đăng nhập). Triển khai bằng **AWS Amplify Hosting** nối với GitHub: mỗi lần push lên nhánh `main`, Amplify tự build thư mục `frontend/` và đưa lên URL HTTPS.
Lý do chọn Amplify thay vì S3 + CloudFront tự cấu hình: ít bước hơn và có sẵn CI/CD.

### 6.2 Các màn hình
| Màn hình | Chức năng | Route API dùng | Tiêu chí |
|---|---|---|---|
| Đăng nhập | Đăng nhập Cognito; lần đầu bắt buộc đổi mật khẩu | (Cognito) | C21 |
| Dashboard | 5 chỉ số (tổng, % hài lòng, % tiêu cực, % cần chú ý, lỗi); biểu đồ tròn 4 nhãn; cột chồng theo ngày (7/30/90 ngày); top từ khóa theo nhãn. Tự làm mới 10 giây | `GET /dashboard/summary`, `/timeseries`, `/keyphrases` | C10, C14, C15 |
| Phân tích 1 bình luận | Nhập bình luận (đếm ký tự ≤ 1.000), tên sản phẩm, số sao → hiện nhãn, độ tin cậy, từ khóa, lý do cần kiểm tra. Lỗi 502 → nút "Thử lại" | `POST /reviews`, `POST /reviews/{id}/retry` | C09 |
| Import CSV | Kiểm tra đuôi `.csv` và dung lượng ngay trên trình duyệt → xin presigned POST → upload thẳng S3 → theo dõi tiến độ (thanh %, thành công / lỗi / không hợp lệ, mẫu lỗi) → "Thử lại các dòng lỗi"; lịch sử import | `POST /imports`, `GET /imports`, `GET /imports/{id}`, `POST /imports/{id}/retry-failed` | C11, C12, C13 |
| Bình luận | Lọc theo nhãn, tháng; tìm chuỗi con; "chỉ hiện cần kiểm tra"; gắn/bỏ cờ thủ công; tải thêm theo trang (cursor) | `GET /reviews`, `PATCH /reviews/{id}` | C16, C17 |

[Chèn ảnh chụp: EV-xx đăng nhập, Dashboard 4 nhãn, Import PROCESSING và COMPLETED, Bình luận có cờ, Top từ khóa – **ảnh từ hệ thống thật**, không dùng ảnh chế độ mock]

### 6.3 Tích hợp
- **Xác thực**: sau khi đăng nhập, frontend lấy **ID token** (JWT) và gửi trong header `Authorization: Bearer <token>` ở mọi lời gọi API. API Gateway HTTP API kiểm tra token bằng JWT authorizer. Token hết hạn hoặc API trả 401 → ứng dụng tự quay về trang đăng nhập.
- **Upload CSV bằng presigned POST**: frontend gọi `POST /imports` để nhận URL và các trường ký sẵn, rồi gửi file **thẳng lên S3**, không đi qua API Gateway/Lambda. Nhờ vậy không vướng giới hạn kích thước/thời gian của API, không tốn Lambda để chuyển dữ liệu, và S3 tự từ chối file vượt dung lượng hoặc sai thư mục.
- **Theo dõi trạng thái bằng polling**: sau khi upload, frontend gọi `GET /imports/{id}` mỗi **3 giây** cho đến khi trạng thái không còn `CREATED`/`PROCESSING` (dừng hẳn sau 15 phút). Nhóm chọn polling thay vì WebSocket vì đơn giản, đủ cho quy mô vài nghìn dòng.
- **Biến môi trường**: `VITE_API_BASE_URL`, `VITE_COGNITO_USER_POOL_ID`, `VITE_COGNITO_CLIENT_ID`, `VITE_AWS_REGION` lấy từ output của `sam deploy`, đặt trong Amplify. Đây là giá trị công khai (không phải bí mật); Vite nhúng vào lúc build nên **đổi biến phải build lại**.
- **CORS**: URL Amplify phải nằm trong `AllowedOrigin` của API và bucket S3 (M1 cấu hình).

### 6.4 Cách hiển thị kết quả phân tích
- 4 nhãn với tên tiếng Việt và màu cố định: Tích cực (xanh lá), Tiêu cực (đỏ), Trung tính (xám), Hỗn hợp (cam).
- Độ tin cậy hiện theo dải Cao (≥ 80%) / Trung bình (≥ 60%) / Thấp, rê chuột để xem đủ 4 điểm.
- Từ khóa (YAKE) giữ nguyên tiếng Anh, không dịch, đã chuẩn hóa (bỏ mạo từ, bỏ cụm chung chung như "product"); ghi chú rằng từ khóa được gán theo nhãn của **cả bình luận**.
- Mẫu số các tỷ lệ chỉ tính bình luận đã xử lý xong (DONE); bình luận lỗi hiển thị riêng. MIXED không gộp vào Trung tính.
- Lọc theo tháng và biểu đồ theo ngày dùng **ngày của bình luận** (cột `created_at` trong CSV), không phải ngày import. Vì vậy file có ngày cũ (ví dụ 2022–2023) sẽ không hiện ở tháng hiện tại; khi demo cần chọn đúng tháng hoặc dùng file có ngày gần đây.

### 6.5 Chế độ dữ liệu mẫu
Đặt `VITE_USE_MOCK=true` để chạy giao diện với dữ liệu giả, không cần backend. Dùng để phát triển giao diện song song với backend ngay từ tuần đầu (X6) và làm phương án dự phòng khi demo. Bản triển khai trên Amplify luôn tắt chế độ này.

---

## Chương 11. Hạn chế và hướng phát triển

### 11.1 Năm hạn chế chính
1. **Độ chính xác phụ thuộc mô hình dựa trên từ điển (VADER)**, không tinh chỉnh cho đánh giá sản phẩm; kém nhạy hơn mô hình học sâu với câu mỉa mai, câu rất ngắn, ngữ cảnh phức tạp. Giảm thiểu: đo lường (chương 9), hiển thị văn bản gốc, cờ "cần kiểm tra". Không loại bỏ được hoàn toàn.
2. **Tìm kiếm dùng FilterExpression của DynamoDB**: chỉ tìm chuỗi con trong phạm vi tháng/nhãn, không mở rộng được và vẫn tính tiền phần dữ liệu đọc dư.
3. **Từ khóa kém tin cậy hơn nhãn**: là cụm danh từ, đôi khi chung chung, và được gán theo nhãn của cả bình luận.
4. **Quy mô kiểm chứng có hạn**: tối đa 10.000 dòng/file, một nhóm quản trị, [chưa kiểm thử tải – ghi số đo nếu đã chạy file 5.000 dòng]. Không dùng được Comprehend do tài khoản bị chặn (ADR-01).
5. **Bộ đếm bằng transaction và idempotency phức tạp**: bộ đếm toàn cục chia 10 shard `TOTALS#0..9` để tránh điểm nóng; dễ có lỗi tinh vi nếu cài sai; kiểm bằng kịch bản F3, F4, F7 [kết quả: EV-xx].

Hạn chế riêng của giao diện: polling thay vì đẩy thời gian thực; chưa tối ưu cho điện thoại; chưa có kiểm thử tự động cho giao diện (chỉ kiểm thử thủ công E2E).

### 11.2 Hướng phát triển
- Tìm kiếm toàn văn bằng OpenSearch hoặc phân tích tùy ý bằng Athena khi dữ liệu lớn.
- Chuyển lại Amazon Comprehend khi có tài khoản không bị chặn, hoặc dùng mô hình Transformer (ví dụ qua SageMaker / Bedrock) để tăng độ chính xác.
- Phân tích cảm xúc theo khía cạnh (pin, màn hình, giao hàng…) thay vì theo cả bình luận.
- Hỗ trợ bình luận tiếng Việt (cần mô hình đa ngôn ngữ).
- Đẩy trạng thái bằng WebSocket; kiểm thử tải; chia nhỏ bộ đếm toàn cục khi tăng quy mô.

---

## Chương 12. Phân công và bằng chứng

### 12.1 Phân công
| Thành viên | Vai trò | Phụ trách chính | Tiêu chí |
|---|---|---|---|
| M1 · Phạm Thị Thảo Ngân (24133041) | Cloud và hạ tầng | Template SAM, API Gateway + JWT, Cognito, IAM, CloudWatch/SNS, Budgets, deploy & dọn dẹp | C01–C04, C21–C28, C31–C32 |
| M2 · Tô Thủy Tiên (24133062) | NLP và chất lượng | Layer `common` (chuẩn hóa, VADER + YAKE, quy tắc needsReview), `api-reviews`, đánh giá chất lượng trên `eval/`, đo chi phí | C05, C07, C08, C14, C29, C30 |
| M3 · Lâm Ngọc Yến Vy (24133076) | Dữ liệu và pipeline | DynamoDB, `csv-parser`, `api-imports`, SQS/DLQ, `api-dashboard`, kịch bản F1–F7 | C06, C09–C13, C16–C20 |
| M4 · Trần Thị Quế Trân (24133067) | Frontend và tích hợp | React + Vite, Amplify, kiểm thử E2E, kịch bản demo, tổng hợp báo cáo & slide | C01, C12, C15, C17, demo |

Việc chung: mỗi người tự deploy một stack (X1); review chéo M1↔M3, M2↔M4 (X3); họp "đảo vai" (X4); người không viết chức năng thực hiện nghiệm thu (X5); demo thử 2 lần (X7).

### 12.2 Checklist nghiệm thu
| Mã | Nội dung | Bằng chứng | Người kiểm | Đạt |
|---|---|---|---|---|
| C01 | Frontend đã deploy (URL Amplify) | EV-[..] | | ☐ |
| C02 | Hạ tầng tạo từ SAM | EV-[..] | | ☐ |
| C03 | Tái tạo hạ tầng | EV-[..] | | ☐ |
| C04 | API hoạt động | EV-[..] | | ☐ |
| C05 | Lambda thực sự chạy | EV-[..] | | ☐ |
| C06 | S3 nhận file | EV-[..] | | ☐ |
| C07 | Phân tích NLP thực sự chạy (thay Comprehend, ADR-01; EV-01 chứng minh Comprehend bị chặn) | EV-[..] | | ☐ |
| C08 | Chuẩn hóa và kiểm tra đầu vào | EV-[..] | | ☐ |
| C09 | DynamoDB lưu đủ trường | EV-[..] | | ☐ |
| C10 | Dashboard đọc dữ liệu đã lưu | EV-[..] | | ☐ |
| C11 | Xử lý CSV 100 và 1.000 dòng | EV-[..] | | ☐ |
| C12 | Theo dõi trạng thái import | EV-[..] | | ☐ |
| C13 | Xử lý dòng lỗi | EV-[..] | | ☐ |
| C14 | Hiển thị đủ 4 nhãn | EV-[..] | | ☐ |
| C15 | Key Phrases | EV-[..] | | ☐ |
| C16 | Lọc và tìm kiếm | EV-[..] | | ☐ |
| C17 | Cờ cần kiểm tra | EV-[..] | | ☐ |
| C18 | Retry và DLQ | EV-[..] | | ☐ |
| C19 | Idempotency | EV-[..] | | ☐ |
| C20 | Đối soát bộ đếm | EV-[..] | | ☐ |
| C21 | Chưa xác thực bị chặn (401) | EV-[..] | | ☐ |
| C22 | Presigned POST bị ràng buộc | EV-[..] | | ☐ |
| C23 | S3 riêng tư | EV-[..] | | ☐ |
| C24 | IAM tối thiểu | EV-[..] | | ☐ |
| C25 | Log không chứa nội dung bình luận | EV-[..] | | ☐ |
| C26 | Theo dõi được log | EV-[..] | | ☐ |
| C27 | Alarm phát hiện lỗi | EV-[..] | | ☐ |
| C28 | Dashboard CloudWatch | EV-[..] | | ☐ |
| C29 | Đánh giá chất lượng | EV-[..] | | ☐ |
| C30 | Chi phí đo thực tế | EV-[..] | | ☐ |
| C31 | Dọn dẹp | EV-[..] | | ☐ |
| C32 | Budgets hoạt động | EV-[..] | | ☐ |

Phiên bản nộp: tag git `v1.0-demo`, commit `[hash]`. URL demo: [ghi trong file riêng, không để trong mã nguồn].
