# Kiểm duyệt phần việc M4 (Frontend & tích hợp) – 14/12/2026

Đối chiếu với: *Bản thiết kế kỹ thuật ver3* (mục 2, 5.4, 6, 12.1, 14, 15, Phụ lục F) và code trong `D:\CLOUD\frontend`, `D:\CLOUD\docs\M4`.

> **Cập nhật 14/12 (lần 2):** đã đối chiếu với repo nhóm (`D:\CLOUD\repo-nhom`, nhánh `main`): `backend/`, `docs/ADR-01`, `docs/evidence/EV-01`. Xem mục 6.

## 1. Nhiệm vụ M4 theo thiết kế (mục 12.1)
| Việc | Tiêu chí nghiệm thu | Trạng thái |
|---|---|---|
| Giao diện React + Vite: đăng nhập, form nhập, upload CSV, trạng thái import, dashboard, danh sách lọc/tìm | C12, C15, C17 (+ hỗ trợ C10, C14, C16) | ✅ Có đủ 5 màn hình. **Đã sửa lỗi làm build hỏng** (xem mục 2) |
| Amplify Hosting + biến môi trường | C01 | ⚠️ Có `amplify.yml`, README hướng dẫn. **Chưa có bằng chứng đã deploy** (URL thật, ảnh build) |
| Kiểm thử đầu-cuối | E01–E19 | ⚠️ Có checklist, **chưa chạy** (cần stack AWS thật) |
| Kịch bản demo | – | ✅ Có `demo-script.md` (12 bước, kịch bản sự cố) |
| Tổng hợp báo cáo và slide | – | ⚠️ Mới có dàn ý → **đã viết thêm** các chương M4 + bộ slide nháp |

## 2. Lỗi đã sửa trong code
| # | Lỗi | Hậu quả | Cách sửa |
|---|---|---|---|
| 1 | `src/components.jsx` import `'../labels'` (sai đường dẫn, file nằm cùng thư mục) | `npm run build` **thất bại** → Amplify build đỏ, mất C01 | Đổi thành `'./labels'` |
| 2 | Thiếu `package-lock.json` trong khi `amplify.yml` chạy `npm ci` | Amplify build lỗi (`npm ci` bắt buộc có lock file) | Thêm `package-lock.json` |
| 3 | Dashboard vẽ top từ khóa theo trường `text`, nhưng hợp đồng API trong README ghi `{phrase, count}` | Biểu đồ C15 trống nếu backend trả `phrase` | Chấp nhận cả `phrase` lẫn `text` |
| 4 | Lọc bình luận gửi `to=YYYY-MM-31` cho mọi tháng | Tháng 2/4/6/9/11 gửi ngày không tồn tại → backend có thể trả 400 | Tính ngày cuối tháng thật |
| 5 | `rating` gửi dạng chuỗi `"5"` | Backend Python so sánh số có thể lỗi | Gửi dạng số |
| 6 | Polling import chạy mãi nếu import kẹt ở CREATED (ví dụ upload S3 hỏng) | Gọi API vô hạn | Dừng sau 15 phút |

## 3. Đã thêm
- **Chế độ dữ liệu mẫu (mock)**: `VITE_USE_MOCK=true` → chạy toàn bộ giao diện không cần backend/Cognito. Dùng để: làm UI song song (X6), chụp ảnh giao diện cho báo cáo, phương án dự phòng khi mất mạng lúc demo. **Số liệu mock không được đưa vào báo cáo như số đo thật** (mục 11.6).
- `amplify.yml` bản ở **gốc repo** (Amplify chỉ đọc file ở gốc).
- Ảnh chụp 6 màn hình (chế độ mock) trong `docs/M4/screenshots/`.
- Chương báo cáo M4: `docs/M4/bao-cao-chuong-M4.md`. Slide nháp: `docs/M4/slides-M4-draft.pptx`.

## 4. Mâu thuẫn với PDF → đã giải quyết bằng ADR-01 của nhóm
PDF thiết kế (ver3) ghi Comprehend, `ap-southeast-1`, 2 MB / 1.000 dòng. Repo có **ADR-01 (02/12/2026)** thay đổi: Comprehend bị SCP chặn trên tài khoản Free Plan (EV-01) → dùng **VADER + YAKE** trong Lambda Layer; region **`ap-southeast-2`**; **10 MB / 10.000 dòng**; bộ đếm chia 10 shard `TOTALS#0..9`.
→ Code frontend M4 **đã khớp** ADR-01. Tài liệu M4 (báo cáo, slide, demo, checklist E2E) đã sửa theo ADR-01. **Báo cáo chung phải nêu rõ ADR-01**, nếu không giảng viên sẽ thấy báo cáo nói Comprehend mà hệ thống không dùng.

## 5. Việc M4 còn phải tự làm (cần tài khoản AWS / nhóm)
1. **Đưa code frontend lên repo** – hiện `frontend/` trong repo chỉ là khung trống (1 trang giới thiệu, chưa có Cognito, chưa gọi API). Tạo nhánh + pull request, nhờ **M2 review** theo X3.
2. Tạo app Amplify, đặt 4 biến `VITE_*` từ output `sam deploy` (M1), thêm rule rewrite SPA → lấy URL thật, báo M1 cập nhật `AllowedOrigin` (CORS). → **C01**
3. Chạy checklist E2E (E01–E19), mỗi dòng chụp ảnh lưu `docs/evidence/EV-xx`. Theo X5, nhờ thành viên khác chạy phần do M4 viết.
4. Quay video ngắn màn hình Import PROCESSING → COMPLETED (**C12**), chụp Top từ khóa (**C15**), danh sách có cờ (**C17**) trên **dữ liệu thật**.
5. Thay ảnh mock trong slide bằng ảnh thật; điền số liệu từ M2 (đánh giá chất lượng, chi phí).
6. Demo thử toàn đội 2 lần, bấm giờ (X7); đóng gói zip trước 21/12.

## 6. Kết quả đối chiếu với repo nhóm (14/12/2026)
| Hạng mục | Backend (repo) | Frontend M4 | Kết quả |
|---|---|---|---|
| 12 route API | `template.yaml` + 3 Lambda API | `src/api.js` | ✅ Khớp đủ 12 route, đúng method (kể cả PATCH) |
| Xác thực | JWT authorizer, audience = UserPoolClient, cho phép SRP | Gửi **ID token**, đăng nhập SRP | ✅ Khớp |
| CORS | API & S3 cho `AllowedOrigin` + `localhost:5173` | Dev chạy cổng 5173 | ✅ Khớp. **Phải** deploy lại SAM với `AllowedOrigin=<URL Amplify>` (samconfig hiện để localhost) |
| POST /reviews | 201 trả `reviewId, sentiment, scores, keyPhrases, needsReview, reviewReasons`; 502 `ANALYSIS_FAILED + reviewId` | Đọc đúng các trường, có nút Thử lại | ✅ |
| POST /imports | trả `presignedPost {url, fields}`, field `Content-Type: text/csv` | Đọc `presignedPost`, gửi fields rồi file cuối | ✅ |
| Trạng thái import | CREATED, PROCESSING, COMPLETED, COMPLETED_WITH_ERRORS, FAILED | Có đủ nhãn, polling dừng khi hết CREATED/PROCESSING | ✅ |
| errorSamples / failedSamples | `{row, error}` / `{reviewId, rowNumber, errorCode}` | Hiển thị đúng tên trường | ✅ |
| Mã lỗi | EMPTY_TEXT, TEXT_TOO_LONG, ONLY_CSV_ALLOWED, FILE_SIZE_OUT_OF_RANGE, INVALID_UTF8_ENCODING, MISSING_REQUIRED_COLUMN_TEXT, MAX_ROWS_EXCEEDED… | `labels.js` có đủ, dịch tiếng Việt | ✅ |
| Mã lý do needsReview | 5 mã trong `text_utils.py` | `labels.js` có đủ 5 mã | ✅ |
| Dashboard keyphrases | trả `{text, count}` | trước đó dùng `text` | ✅ (đã cho nhận cả `phrase`) |
| Region / giới hạn | ap-southeast-2, 10 MB, 10.000 dòng, 1.000 ký tự | `.env.example`, `config.js` cùng giá trị | ✅ |
| PATCH /reviews/{id} | chỉ trả `{reviewId, needsReview}`, không xoá lý do cũ | Trước đó bỏ cờ vẫn hiện lý do | 🔧 Đã sửa: chỉ hiện lý do khi đang gắn cờ; gắn tay hiện "Gắn cờ thủ công" |

**Điểm cần lưu ý khi demo / báo cáo:**
- **Lọc theo tháng dùng ngày của bình luận** (`created_at` trong CSV), không phải ngày import. File `eval/*.csv` có ngày 2022–2023 nên **không hiện ở tháng 12/2026** và không hiện trên biểu đồ 30 ngày. Khi demo phải chọn đúng tháng, hoặc dùng `frontend/sample-data/sample_reviews_10.csv` (ngày 12/2026).
- Cột `productName` trong CSV **bị backend bỏ qua** (csv-parser chỉ đọc `productId`). Không ảnh hưởng giao diện; đã ghi chú.
- Đã chạy thử `analyzer.py` của nhóm: câu demo *"Great sound, but the ear cushions are uncomfortable."* ra **MIXED** (0,46), có cờ → hợp cho bước 3 của demo.
