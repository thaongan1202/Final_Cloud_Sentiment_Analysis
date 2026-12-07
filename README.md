# Customer Feedback Sentiment Analysis System (AWS Serverless)

Đồ án cuối kỳ Cloud Computing (Nhóm 4 thành viên) — Hệ thống phân tích cảm xúc và trích xuất từ khóa cho bình luận sản phẩm tiếng Anh trên AWS (`ap-southeast-2`).

> **Cập nhật kiến trúc (`ADR-01`):** Do tài khoản AWS Free Plan bị SCP chặn Amazon Comprehend và cố định region ở `ap-southeast-2` (xem `docs/evidence/EV-01-account-and-comprehend-check.md`), hệ thống thay bước gọi Comprehend bằng NLP nội bộ trong Lambda Layer (`vaderSentiment` + `yake`, chi phí \$0) và dùng bộ đếm sharded (`STATS#GLOBAL` / `TOTALS#0..9`) để hỗ trợ file CSV lớn (5.000–10.000+ dòng).

## Cấu trúc thư mục (Monorepo)

```text
├── backend/
│   ├── template.yaml              # AWS SAM template (ap-southeast-2)
│   ├── samconfig.toml
│   ├── layers/common/common/      # Layer dùng chung: chuẩn hóa, VADER+YAKE, DynamoDB transaction
│   ├── functions/
│   │   ├── api_reviews/           # POST/GET /reviews, /reviews/{id}, retry, patch
│   │   ├── api_imports/           # POST/GET /imports, presigned POST, retry-failed
│   │   ├── api_dashboard/         # GET /dashboard/summary, timeseries, keyphrases
│   │   ├── csv_parser/            # S3 ObjectCreated -> parse CSV -> DynamoDB + SQS
│   │   └── sentiment_worker/      # SQS consumer -> lease lock -> NLP -> TransactWriteItems
│   └── tests/                     # Unit & integration tests (pytest + moto)
├── eval/                          # Mẫu Amazon Reviews 2023, hướng dẫn gán nhãn, script đo Mục 8.4
├── docs/
│   ├── ADR-01-comprehend-to-local-nlp-and-region.md
│   ├── diagrams/
│   │   ├── architecture-overview.png
│   │   └── data-pipeline-and-ddb-flow.png
│   └── evidence/EV-01-account-and-comprehend-check.md
└── frontend/                      # (M4) React + Vite + Amplify Hosting
```

## Phân công 4 thành viên (theo Mục 12 & ADR-01)

- **M1 (Cloud & Hạ tầng):** `backend/template.yaml`, `samconfig.toml`, API Gateway + Cognito JWT, CloudWatch Alarms/Logs/Dashboard, SNS, Budgets, quy trình deploy/dọn dẹp.
- **M2 (NLP & Chất lượng):** `backend/layers/common/` (`analyzer.py`, `text_utils.py`), `api_reviews`, logic phân tích trong `sentiment_worker`, gán nhãn & đánh giá trên `eval/`.
- **M3 (Dữ liệu & Pipeline):** `backend/layers/common/common/db.py`, `csv_parser`, `api_imports`, cấu hình SQS + DLQ + `ReportBatchItemFailures`, `api_dashboard`, kiểm thử chịu lỗi F1–F7.
- **M4 (Frontend & Tích hợp):** `frontend/` (React + Vite: đăng nhập Cognito, form nhập, upload CSV, tiến trình import, dashboard, lọc/tìm kiếm), kết nối AWS Amplify Hosting, kiểm thử E2E & tổng hợp báo cáo.

## Chạy kiểm thử cục bộ (Local Unit Tests)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/layers/common/requirements.txt boto3 pytest "moto[dynamodb,s3,sqs]"
.venv/bin/pytest backend/tests -v
```

## Triển khai Backend lên AWS (`ap-southeast-2`)

```bash
cd backend
sam validate
sam build
sam deploy --guided   # Chọn region ap-southeast-2
```

---

## Kiến trúc & Mô phỏng luồng chạy hệ thống

### 1. Sơ đồ kiến trúc tổng thể
![Kiến trúc AWS Serverless](docs/diagrams/architecture-overview.png)

```text
┌─────────────────────────────────────────────────────────────────────────┐
│  Quản trị viên (Browser HTTPS)                                          │
│  ├── AWS Amplify Hosting (React + Vite)                                 │
│  └── Đăng nhập Amazon Cognito (User Pool + nhóm admin) ──▶ JWT IdToken  │
└───────────────────┬──────────────────────────────────┬──────────────────┘
                    │ (Luồng A & Dashboard: HTTPS+JWT) │ (Luồng B: Presigned POST)
                    ▼                                  ▼
┌───────────────────────────────────────┐    ┌────────────────────────────┐
│  API Gateway (HTTP API + JWT Auth)    │    │  Amazon S3 (UploadBucket)  │
│  ├── POST/GET/PATCH /reviews          │    │  └── uploads/<importId>/   │
│  ├── POST/GET /imports                │    └─────────────┬──────────────┘
│  └── GET /dashboard/*                 │                  │ ObjectCreated
└──────┬───────────────┬───────────┬────┘                  ▼
       │               │           │         ┌────────────────────────────┐
       ▼               ▼           ▼         │  Lambda: csv-parser        │
┌─────────────┐ ┌─────────────┐ ┌──────────┐ │  (Parse <=10.000 dòng)    │
│ api-reviews │ │ api-imports │ │api-dash  │ └──────┬─────────────┬───────┘
└──────┬──────┘ └──────┬──────┘ └────┬─────┘        │             │ SendMessageBatch
       │               │             │              │             ▼
       │  (Dùng chung CommonLayer: VADER + YAKE $0) │   ┌──────────────────────┐
       │               │             │              │   │ SQS ReviewQueue      │──3x lỗi──▶ [ReviewDLQ] ──▶ CloudWatch Alarm ──▶ SNS Email
       │               │             │              │   └──────────┬───────────┘
       │               │             │              │              │ Batch=10, MaxConcurrency=5
       │               │             │              │              ▼
       │               │             │              │   ┌──────────────────────┐
       │               │             │              │   │ sentiment-worker     │
       │               │             │              │   │ (Lease Lock + NLP)   │
       │               │             │              │   └──────────┬───────────┘
       ▼               ▼             ▼              ▼              ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  Amazon DynamoDB (FeedbackTable - Single Table + 3 GSI + Sharded TOTALS)│
└─────────────────────────────────────────────────────────────────────────┘
```

### 2. Sơ đồ luồng CSV bất đồng bộ & DynamoDB Single-Table
![Luồng xử lý CSV & DynamoDB](docs/diagrams/data-pipeline-and-ddb-flow.png)

### 3. Mô phỏng Luồng A — Phân tích đồng bộ 1 bình luận (`POST /reviews`)

1. Người dùng đăng nhập Cognito lấy `IdToken` (JWT), gửi bình luận tiếng Anh:
```json
POST /reviews
Authorization: Bearer <JWT_ID_TOKEN>
{
  "text": "Excellent blender, works super fast and quiet!",
  "rating": 5
}
```
2. `api-reviews` chuẩn hóa văn bản, chạy `VADER + YAKE` trong `CommonLayer`, ghi nguyên tử vào DynamoDB (`TransactWriteItems`) và trả về:
```json
HTTP 201 Created
{
  "reviewId": "28d8ac03-1688-43bf-b581-3a797c71192d",
  "status": "DONE",
  "sentiment": "POSITIVE",
  "scores": { "positive": 0.8156, "negative": 0.0, "neutral": 0.1844, "mixed": 0.0 },
  "keyPhrases": [
    { "text": "works super fast", "score": 0.8579 },
    { "text": "excellent blender", "score": 0.7955 }
  ],
  "needsReview": false,
  "reviewReasons": [],
  "reviewDate": "2026-12-03"
}
```

### 4. Mô phỏng Luồng B — Upload CSV hàng loạt bất đồng bộ

1. Frontend gọi `POST /imports` (`fileName`, `fileSize`) → nhận `importId` và `presignedPost`, upload thẳng file CSV lên S3 (`HTTP 204`).
2. `csv-parser` nhận sự kiện `ObjectCreated`, kiểm tra UTF-8, ghi các dòng hợp lệ ở trạng thái `PENDING` và đẩy từng `reviewId` vào SQS (`SendMessageBatch`).
3. `sentiment-worker` lấy batch 10 tin từ SQS, khóa Lease (`PENDING → PROCESSING`), phân tích NLP, cập nhật `DONE` + cộng sharded counter `TOTALS#0..9`.
4. Frontend poll `GET /imports/{id}` và làm mới Dashboard (`GET /dashboard/summary`):
```json
GET /imports/5ed06336-0d3d-49bd-90c1-5fba3fd3ac2b
{
  "status": "COMPLETED",
  "totalRows": 20,
  "validRows": 20,
  "processed": 20,
  "failed": 0
}

GET /dashboard/summary
{
  "total": 21,
  "positive": 15,
  "negative": 3,
  "neutral": 2,
  "mixed": 1,
  "failed": 0,
  "satisfactionRate": 0.7143,
  "negativeRate": 0.1429,
  "attentionRate": 0.1905
}
```
