# Customer Feedback Sentiment Analysis System (AWS Serverless)

Đồ án cuối kỳ Cloud Computing (Nhóm 4 thành viên) — Hệ thống phân tích cảm xúc và trích xuất từ khóa cho bình luận sản phẩm tiếng Anh trên AWS (`ap-southeast-2`).

> **Cập nhật kiến trúc (`ADR-01`):** Do tài khoản AWS Free Plan bị SCP chặn Amazon Comprehend và cố định region ở `ap-southeast-2` (xem `docs/evidence/EV-01-account-and-comprehend-check.md`), hệ thống thay bước gọi Comprehend bằng NLP nội bộ trong Lambda Layer (`vaderSentiment` + `yake`, chi phí \$0) và dùng bộ đếm sharded (`STATS#GLOBAL` / `TOTALS#0..9`) để hỗ trợ file CSV lớn (5.000–10.000+ dòng).

## Cấu trúc thư mục (Monorepo)

```text
├── backend/
│   ├── template.yaml              # AWS SAM template (ap-southeast-2)
│   ├── samconfig.toml
│   ├── layers/common/             # Layer dùng chung: chuẩn hóa, VADER+YAKE, DynamoDB transaction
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
│   └── evidence/EV-01-account-and-comprehend-check.md
└── frontend/                      # (M4) React + Vite + Amplify Hosting
```

## Phân công 4 thành viên (theo Mục 12 & ADR-01)

- **M1 (Cloud & Hạ tầng):** `backend/template.yaml`, `samconfig.toml`, API Gateway + Cognito JWT, CloudWatch Alarms/Logs/Dashboard, SNS, Budgets, quy trình deploy/dọn dẹp.
- **M2 (NLP & Chất lượng):** `backend/layers/common/` (`analyzer.py`, `text_utils.py`), `api_reviews`, logic phân tích trong `sentiment_worker`, gán nhãn & đánh giá trên `eval/`.
- **M3 (Dữ liệu & Pipeline):** `backend/layers/common/python/common/db.py`, `csv_parser`, `api_imports`, cấu hình SQS + DLQ + `ReportBatchItemFailures`, `api_dashboard`, kiểm thử chịu lỗi F1–F7.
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
