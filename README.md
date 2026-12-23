# Customer Feedback Sentiment Analysis System (AWS Serverless)

Hệ thống **Phân tích cảm xúc và phản hồi khách hàng (Sentiment Analysis)** xây dựng theo kiến trúc **AWS Serverless hướng sự kiện (Event-driven)** tại region `ap-southeast-2` (Sydney), hỗ trợ quản trị viên phân tích từng bình luận tức thì (đồng bộ) hoặc nhập hàng loạt tệp CSV tới 10.000 dòng (bất đồng bộ), trích xuất cụm từ khóa, tự động gắn cờ trường hợp cần kiểm tra và trực quan hóa xu hướng trên Dashboard.

| Thông tin | Chi tiết |
|---|---|
| **Trường / Khoa** | Trường ĐH Công nghệ Kỹ thuật TP. Hồ Chí Minh (HCMUTE) — Khoa Công nghệ Thông tin |
| **Học phần** | Điện toán đám mây (`CLCO432779`) — Lớp `261CLCO432779_01` — Năm học `2026–2027 (HK1)` |
| **Giảng viên hướng dẫn** | ThS. Hoàng Thái Xuân Khoa |
| **Nhóm thực hiện** | Nhóm 10 (Group10) |
| **Link Website (Live Demo)** | https://final-cloud-sentiment-analysis.amplify.app/ |
| **Mã nguồn (GitHub)** | https://github.com/thaongan1202/Final_Cloud_Sentiment_Analysis |

---

## 1. Thành viên nhóm & Phân công trách nhiệm

| STT | MSSV | Họ và tên | Vai trò chính | Phạm vi phụ trách |
|---:|---|---|---|---|
| 1 | `24133041` | **Phạm Thị Thảo Ngân** | Cloud & Hạ tầng | AWS SAM (`template.yaml`, `samconfig.toml`), IAM Least Privilege, Amazon Cognito, API Gateway (JWT, CORS, Throttling), CloudWatch Logs/Dashboard/Alarms, SNS, quy trình deploy & dọn tài nguyên |
| 2 | `24133062` | **Tô Thủy Tiên** | NLP & Chất lượng | Lambda Layer `CommonLayer` (VADER + YAKE), quy tắc 4 nhãn & `needsReview`, `api-reviews`, gán nhãn & đánh giá chất lượng trong `eval/` |
| 3 | `24133076` | **Lâm Ngọc Yến Vy** | Dữ liệu & Pipeline | Thiết kế DynamoDB Single-Table + 3 GSI, `csv-parser`, `api-imports`, SQS + DLQ, `sentiment-worker`, `api-dashboard`, kiểm thử chịu lỗi & idempotency |
| 4 | `24133067` | **Trần Thị Quế Trân** | Frontend & Tích hợp | Giao diện React + Vite (Đăng nhập, Dashboard, Phân tích 1 bình luận, Import CSV, Danh sách bình luận), AWS Amplify Hosting, `spa-fallback.mjs`, kiểm thử E2E |

---

## 2. Tài khoản đăng nhập Demo (Amazon Cognito)

> **Lưu ý:** Hệ thống tắt tự đăng ký công khai (`AllowAdminCreateUserOnly: true`). Chỉ tài khoản thuộc nhóm **`admin`** trong Amazon Cognito User Pool mới có quyền truy cập API và giao diện quản trị (tài khoản không thuộc nhóm `admin` sẽ nhận `403 ADMIN_REQUIRED`).

- **URL truy cập:** https://final-cloud-sentiment-analysis.amplify.app/
- **Email quản trị:** `<điền-email-tài-khoản-demo>`
- **Mật khẩu:** `<điền-mật-khẩu-demo>`

*(Nhóm tự điền thông tin tài khoản demo đã tạo trong Cognito User Pool `feedback-sentiment-users-dev` trước khi nộp. Nếu repository GitHub ở chế độ công khai, cân nhắc đổi mật khẩu hoặc vô hiệu hóa tài khoản sau khi kết thúc chấm điểm.)*

---

## 3. Tính năng chính

- **Xác thực & Phân quyền đa lớp:** Đăng nhập qua Amazon Cognito (SRP), bảo vệ toàn bộ 12 tuyến API bằng JWT Authorizer trên API Gateway HTTP API và kiểm tra nhóm `admin` ở tầng Lambda (`admin_api`).
- **Luồng A — Phân tích đồng bộ 1 bình luận (`POST /reviews`):** Chuẩn hóa văn bản tiếng Anh (≤ 1.000 ký tự), phân loại 4 nhãn (`POSITIVE`, `NEGATIVE`, `NEUTRAL`, `MIXED`), trích tối đa 10 cụm từ khóa (YAKE), tự động gắn cờ `needsReview` theo 6 quy tắc (`MIXED_SENTIMENT`, `LOW_CONFIDENCE`, `VERY_SHORT_TEXT`, `SUSPECTED_NON_ENGLISH`, `SUSPECTED_IRONY`, `RATING_CONFLICT`) và ghi nguyên tử bằng DynamoDB `TransactWriteItems`.
- **Luồng B — Nhập hàng loạt tệp CSV bất đồng bộ:** Tải tệp `.csv` UTF-8 (≤ 10 MB, ≤ 10.000 dòng) trực tiếp lên Amazon S3 qua **Presigned POST** (hạn 300 giây), kích hoạt `csv-parser` → kiểm tra cấu trúc/từ chối thiếu cột `text` hoặc cột trùng tên (`DUPLICATE_COLUMN_NAMES`) → đẩy từng dòng vào **Amazon SQS** → `sentiment-worker` xử lý song song (`BatchSize = 10`, `MaximumConcurrency = 5`, khóa thuê 120 giây, `ReportBatchItemFailures`) → tin lỗi quá 3 lần chuyển **Dead-Letter Queue** và gửi cảnh báo CloudWatch qua **SNS**.
- **Đảm bảo tính bất biến (Idempotency):** Chống đếm trùng khi S3 phát lại sự kiện `ObjectCreated` (`_claim_import`, `queuedAt`, `sourceETag`) hoặc SQS giao lặp thông điệp (khóa thuê + cập nhật có điều kiện).
- **Dashboard, Lọc, Gắn cờ & Thử lại:** Đọc bộ đếm tổng hợp (`STATS#GLOBAL` phân mảnh 10 shard `TOTALS#0..9`, `STATS#DAY`, `KP#<nhãn>`), lọc bình luận theo nhãn/tháng/cờ/từ khóa, gắn hoặc bỏ cờ thủ công (`PATCH /reviews/{id}`) và thử lại bình luận/dòng lỗi.

---

## 4. Kiến trúc hệ thống trên AWS Serverless

### 4.1 Sơ đồ kiến trúc tổng thể (AWS Architecture Icons — draw.io)

![Kiến trúc hệ thống phân tích cảm xúc trên AWS Serverless](KienTrucAWS.png)

- File nguồn chỉnh sửa trên diagrams.net: [`KienTrucAWS.drawio`](KienTrucAWS.drawio) | Bản vector: [`KienTrucAWS.svg`](KienTrucAWS.svg)

### 4.2 Các dịch vụ AWS sử dụng (11 dịch vụ, Region `ap-southeast-2`)

| Dịch vụ AWS | Vai trò trong hệ thống |
|---|---|
| **AWS Amplify Hosting** | Build tự động từ GitHub nhánh `main` và phân phối giao diện React SPA qua HTTPS (CloudFront CDN) |
| **Amazon Cognito** | Quản lý tài khoản quản trị (`UserPool`), nhóm quyền `admin` và cấp JWT `IdToken` |
| **Amazon API Gateway (HTTP API)** | Cổng HTTPS cho 12 tuyến REST, tích hợp `CognitoJwt` DefaultAuthorizer, CORS và throttling (25 rps / burst 50) |
| **AWS Lambda (5 hàm + 1 Layer)** | `api-reviews`, `api-imports`, `api-dashboard` (256 MB, 15s); `csv-parser` (512 MB, 120s); `sentiment-worker` (512 MB, 30s); dùng chung `CommonLayer` chứa VADER + YAKE (theo quyết định ADR-01 do SCP tài khoản chặn Amazon Comprehend) |
| **Amazon S3** | Bucket riêng tư (bật đủ 4 tùy chọn Block Public Access, mã hóa AES-256, bắt buộc HTTPS), nhận CSV qua Presigned POST và phát sự kiện `s3:ObjectCreated:*` |
| **Amazon SQS + DLQ** | Hàng đợi chính (`VisibilityTimeout = 180s`, `maxReceiveCount = 3`) đệm các dòng CSV và chuyển tin lỗi kéo dài sang Dead-Letter Queue (lưu 14 ngày) |
| **Amazon DynamoDB** | Bảng duy nhất `feedback-sentiment-dev` (On-Demand, SSE, 3 chỉ mục GSI1/GSI2/GSI3) hỗ trợ `TransactWriteItems` |
| **Amazon CloudWatch** | 5 Log Groups JSON có cấu trúc (giữ 14 ngày, không ghi nội dung bình luận), 1 Dashboard 4 biểu đồ, 2 Alarms (DLQ > 0 và Worker Errors > 0) |
| **Amazon SNS** | Gửi email cảnh báo khi CloudWatch Alarm kích hoạt |
| **AWS IAM** | Role riêng với quyền tối thiểu (Least Privilege) cho từng hàm Lambda |
| **AWS SAM / CloudFormation** | Khai báo toàn bộ 44 tài nguyên backend dưới dạng mã trong `backend/template.yaml` |

### 4.3 Các sơ đồ kỹ thuật bổ sung (`diagrams_final/`)

| Sơ đồ | Tệp ảnh | Tệp vector |
|---|---|---|
| Sơ đồ hoạt động tổng quát của quản trị viên | [`Activity_Workflow.png`](diagrams_final/Activity_Workflow.png) | [`Activity_Workflow.svg`](diagrams_final/Activity_Workflow.svg) |
| Sơ đồ trạng thái vòng đời lô nhập CSV | [`Import_State_Machine.png`](diagrams_final/Import_State_Machine.png) | [`Import_State_Machine.svg`](diagrams_final/Import_State_Machine.svg) |
| Cơ chế Lease Lock, Retry một phần & DLQ | [`Retry_DLQ_Flow.png`](diagrams_final/Retry_DLQ_Flow.png) | [`Retry_DLQ_Flow.svg`](diagrams_final/Retry_DLQ_Flow.svg) |
| Quy trình triển khai AWS SAM & Amplify | [`Deploy_Pipeline.png`](diagrams_final/Deploy_Pipeline.png) | [`Deploy_Pipeline.svg`](diagrams_final/Deploy_Pipeline.svg) |

---

## 5. Danh sách API Endpoints (tất cả yêu cầu JWT + nhóm `admin`)

| Phương thức & Đường dẫn | Hàm Lambda | Chức năng |
|---|---|---|
| `POST /reviews` | `api-reviews` | Phân tích 1 bình luận (Luồng A), trả `201 Created` |
| `GET /reviews` | `api-reviews` | Danh sách bình luận (lọc nhãn, tháng, khoảng ngày, `needsReview`, tìm chuỗi, phân trang cursor) |
| `GET /reviews/{id}` | `api-reviews` | Xem chi tiết một bình luận |
| `PATCH /reviews/{id}` | `api-reviews` | Gắn hoặc bỏ cờ `needsReview` thủ công |
| `POST /reviews/{id}/retry` | `api-reviews` | Thử lại bình luận ở trạng thái `FAILED` |
| `POST /imports` | `api-imports` | Tạo lô import mới và trả về S3 Presigned POST (hạn 300s) |
| `GET /imports` | `api-imports` | Lịch sử các lô import CSV |
| `GET /imports/{id}` | `api-imports` | Xem tiến độ lô (`totalRows`, `validRows`, `processed`, `failed`, mẫu lỗi) |
| `POST /imports/{id}/retry-failed` | `api-imports` | Đưa lại các dòng lỗi của lô vào SQS |
| `GET /dashboard/summary` | `api-dashboard` | Tổng hợp 4 nhãn, tỷ lệ hài lòng, tiêu cực và cần chú ý |
| `GET /dashboard/timeseries` | `api-dashboard` | Số lượng phản hồi theo ngày (`from`, `to`) |
| `GET /dashboard/keyphrases` | `api-dashboard` | Top 20 cụm từ khóa phổ biến theo nhãn |

---

## 6. Cấu trúc thư mục dự án

```text
Final_Cloud_PJ/
├── README.md
├── amplify.yml                              # Cấu hình build tự động cho AWS Amplify Hosting
├── KienTrucAWS.drawio / .svg / .png         # Sơ đồ kiến trúc AWS tổng thể (AWS4 Icons)
├── diagrams_final/                          # Bộ sơ đồ kỹ thuật bổ sung (.svg, .png)
├── backend/
│   ├── template.yaml                        # AWS SAM template (CloudFormation IaC)
│   ├── samconfig.toml                       # Tham số triển khai (ap-southeast-2)
│   ├── layers/common/                       # CommonLayer: VADER, YAKE, DynamoDB, HTTP/Auth utils
│   │   ├── requirements.txt
│   │   └── common/ (analyzer.py, config.py, db.py, http_utils.py, text_utils.py)
│   ├── functions/
│   │   ├── api_reviews/app.py
│   │   ├── api_imports/app.py
│   │   ├── api_dashboard/app.py
│   │   ├── csv_parser/app.py
│   │   └── sentiment_worker/app.py
│   ├── scripts/reconcile_stats.py           # Công cụ đối soát bộ đếm DynamoDB
│   └── tests/                               # 31 ca kiểm thử tự động (pytest + Moto)
├── frontend/
│   ├── package.json, vite.config.js
│   ├── scripts/spa-fallback.mjs             # Tạo bản sao index.html cho các đường dẫn SPA
│   ├── sample-data/sample_reviews_10.csv    # Tệp CSV mẫu kiểm thử Luồng B
│   └── src/
│       ├── App.jsx, api.js, auth.js, config.js, labels.js, mock.js
│       └── pages/ (Login.jsx, Dashboard.jsx, Analyze.jsx, Imports.jsx, Reviews.jsx)
└── eval/                                    # Tập dữ liệu & script đánh giá chất lượng NLP
    ├── evaluate.py, check_local_pipeline.py, label_helper.py
    ├── hard_cases_40.csv, test_350.csv, demo_small_20.csv, demo_large_5000.csv
    └── results/hard_cases_40_report.md
```

---

## 7. Hướng dẫn chạy cục bộ & kiểm thử

### 7.1 Kiểm thử Backend (Python 3.12+ / `pytest` + Moto)

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/layers/common/requirements.txt boto3 pytest "moto[dynamodb,s3,sqs]"
pytest backend/tests -v
python eval/check_local_pipeline.py
```

**Windows PowerShell:**
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\layers\common\requirements.txt boto3 pytest "moto[dynamodb,s3,sqs]"
.\.venv\Scripts\python.exe -m pytest backend\tests -v
$env:PYTHONIOENCODING="utf-8"
.\.venv\Scripts\python.exe eval\check_local_pipeline.py
```

### 7.2 Chạy Frontend (Node.js 20+ / Vite)

```bash
cd frontend
npm ci

# Chạy chế độ dữ liệu giả lập (không cần kết nối AWS)
VITE_USE_MOCK=true npm run dev       # Mở http://localhost:5173

# Build bản production (tự động chạy postbuild spa-fallback.mjs)
npm run build
```

---

## 8. Triển khai lên AWS (`ap-southeast-2`)

### 8.1 Backend (AWS SAM CLI + Docker)

```bash
cd backend
sam validate --lint --region ap-southeast-2
sam build --use-container
sam deploy --guided --region ap-southeast-2
# Stack name: feedback-sentiment-dev | EnvironmentName: dev
# AllowedOrigin: https://final-cloud-sentiment-analysis.amplify.app
```

### 8.2 Frontend (AWS Amplify Hosting)
1. Kết nối repository GitHub (nhánh `main`) trong AWS Amplify Console — Amplify tự nhận `amplify.yml`.
2. Cấu hình các biến môi trường lấy từ **Stack Outputs**: `VITE_API_BASE_URL`, `VITE_COGNITO_USER_POOL_ID`, `VITE_COGNITO_CLIENT_ID`, `VITE_AWS_REGION=ap-southeast-2`, `VITE_USE_MOCK=false`.
3. Tạo người dùng trong Cognito User Pool `feedback-sentiment-users-dev` và **thêm vào nhóm `admin`**.

### 8.3 Dọn dẹp tài nguyên sau thử nghiệm
```bash
cd backend
sam delete --stack-name feedback-sentiment-dev --region ap-southeast-2
```

---

## 9. Tóm tắt kết quả kiểm thử & Hạn chế hiện tại

- **Kiểm thử tự động (Moto + pytest):** **31/31 ca đạt**; script kiểm tra luồng cục bộ `eval/check_local_pipeline.py` đạt **4/4**.
- **Kiểm thử đầu cuối trên AWS thực tế:** **15 ca kiểm thử (E01–E15)** đều ghi nhận kết quả đạt qua các đợt kiểm thử (10/11 ca ban đầu đạt; ca `E11` lỗi 404 SPA đã khắc phục bằng `spa-fallback.mjs` và kiểm tra lại đạt; 4 ca bổ sung `E12` phân quyền 403, `E13` từ chối cột trùng tên, `E14` CORS preflight và `E15` phát lại sự kiện S3 — `csv-parser` gọi thêm 1 lần, 0 lỗi, lô hoàn tất 10/10 dòng, tổng Dashboard giữ nguyên `189` — đều đạt).
- **Chất lượng NLP trên tập 40 câu khó (`hard_cases_40.csv`):** Độ chính xác **55% (22/40)**, Macro-F1 **0,5524**, tỷ lệ gắn cờ `needsReview` **52,5% (21/40)**.
- **Hạn chế cần tiếp tục hoàn thiện:** Các ca `E02–E10` chưa được kiểm thử hồi quy đầy đủ trên phiên bản mới nhất; chưa đo tải chính thức lô 10.000 dòng trên AWS; VADER còn yếu với câu mỉa mai (`25%` trên nhóm sarcasm) và chỉ hỗ trợ tiếng Anh; chưa bật DynamoDB PITR và vai trò chỉ xem (`viewer`).
