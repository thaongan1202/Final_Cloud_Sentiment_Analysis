# Frontend – Customer Feedback Sentiment Analysis (M4)

React 18 + Vite, đăng nhập Cognito, gọi API Gateway HTTP API (JWT), upload CSV thẳng lên S3 (presigned POST).

## Chạy local
```bash
cd frontend
cp .env.example .env.local   # điền giá trị từ output của sam deploy (M1)
npm install
npm run dev                  # http://localhost:5173 (phải nằm trong ALLOWED_ORIGIN của API/S3)
```

## Chạy với dữ liệu mẫu (không cần backend)
Đặt `VITE_USE_MOCK=true` trong `.env.local` rồi `npm run dev`. Đăng nhập bằng tên bất kỳ. Dùng để làm UI song song (X6), chụp ảnh giao diện, dự phòng khi demo mất mạng. **Không** dùng số liệu mock trong báo cáo. Trên Amplify thật để `false` (hoặc không đặt).

## Deploy Amplify (C01)
1. Amplify Console → Host web app → GitHub → chọn repo + nhánh `main`.
2. Monorepo: App root = `frontend`. File `amplify.yml` đặt ở **gốc repo** (copy `frontend/amplify.yml`, đã có `appRoot: frontend`).
3. Environment variables: `VITE_API_BASE_URL`, `VITE_COGNITO_USER_POOL_ID`, `VITE_COGNITO_CLIENT_ID`, `VITE_AWS_REGION`.
4. Sau khi có URL Amplify → báo M1 đặt `AllowedOrigin` và `sam deploy` lại (CORS API + S3), rồi **Redeploy** build Amplify nếu đổi biến VITE_*.
5. SPA routing: Amplify → Rewrites and redirects → thêm
   `</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json)$)([^.]+$)/>` → `/index.html` (200 Rewrite).

## Hợp đồng API (đã đối chiếu với `backend/functions/*` ngày 14/12/2026)
Route đúng theo mục 5.4 và `backend/template.yaml`. Region `ap-southeast-2` (ADR-01).

| Route | Request | Response mong đợi |
|---|---|---|
| POST /reviews | `{text, language:"en", productName?, rating?}` | 201: `{reviewId, status, sentiment, scores{positive,negative,neutral,mixed}, keyPhrases[{text,score}], needsReview, reviewReasons[], reviewDate}`. 400: `{error}`. 502: `{error:"ANALYSIS_FAILED", reviewId}` |
| GET /reviews | query `sentiment, month, from, to, q, needsReview, cursor` (có sentiment → dùng from/to; không → dùng month) | `{items:[review], nextCursor}` |
| POST /imports | `{fileName, fileSize}` | 201: `{importId, s3Key, presignedPost:{url, fields{}}}` (hết hạn 300 s) |
| GET /imports | – | `{items:[import]}` |
| GET /imports/{id} | – | `{importId, fileName, status, totalRows, validRows, invalidRows, processed, failed, errorSamples[{row,error}], failedSamples[{reviewId,rowNumber,errorCode}], createdAt, completedAt}`; status: CREATED → PROCESSING → COMPLETED / COMPLETED_WITH_ERRORS / FAILED |
| GET /dashboard/summary | – | `{total, positive, negative, neutral, mixed, failed, satisfactionRate, negativeRate, attentionRate}` |
| GET /dashboard/timeseries | `from, to` (YYYY-MM-DD) | `{items:[{date, total, positive, negative, neutral, mixed}]}` |
| GET /dashboard/keyphrases | `sentiment` | `{sentiment, items:[{text, count, lastSeen}]}` (top 20) |

Token gửi lên là **ID token** (`Authorization: Bearer <idToken>`); JWT authorizer của HTTP API phải dùng audience = App Client ID.

## Mapping checklist
- C01: Amplify URL + build thành công. C12: màn hình Imports (PROCESSING → COMPLETED, polling 3s).
- C15: Dashboard → Top từ khóa. C17: Bình luận → cột "Cần kiểm tra" (reviewReasons).
- C14/C16: Dashboard 4 nhãn; Bình luận lọc theo nhãn + tìm trong tháng.
