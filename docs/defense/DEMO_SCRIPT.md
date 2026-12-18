# Kịch bản demo

Chuẩn bị trước giờ bằng cách chạy TEST_PLAN. Mở sẵn source, PDF chương 4–6 và log. Dữ liệu gồm câu “Great sound, but the ear cushions are uncomfortable.”, ba sao, frontend/sample-data/sample_reviews_10.csv và một tệp lỗi có header comment,rating. Chỉ ghi trên stack demo đã được duyệt. Đọc số ban đầu, không xóa dữ liệu. Trên AWS so chênh lệch với mốc ban đầu. Nếu dùng bản ghi local, nói rõ Playwright, phiên mẫu và Moto.

## Năm phút

- 0:00–0:40. M1 mở Hình 4.1, chỉ ba điểm kích hoạt HTTP, tệp và hàng đợi. Nêu rõ mức kiểm chứng.
- 0:40–1:35. M2 mở Phân tích 1 bình luận, nhập câu tai nghe và ba sao, nhấn Phân tích. Chỉ MIXED, cụm từ và lý do gắn cờ.
- 1:35–2:45. M3 mở Import CSV, chọn tệp mười dòng, nhấn Tải lên và phân tích. Đọc 10/10 và giải thích mã lô, SQS, lease. Nếu còn xử lý chuyển qua sơ đồ, không gửi trùng.
- 2:45–4:10. M4 chọn Bình luận, tháng 12/2026, Tiêu cực, nhập worst. Gắn cờ, bật chỉ hiện cần kiểm tra, bỏ cờ. Trở về Dashboard, đối chiếu mức tăng 11 nếu không có hoạt động khác.
- 4:10–5:00. Mở T14 và Bảng 6.2. Nêu 22/40, giải thích đây là tập khó. Chốt phần chưa kiểm chứng.

## Mười phút

- 0:00–1:00. Nêu vấn đề số sao bỏ sót ý trái chiều, mục tiêu và phạm vi tiếng Anh.
- 1:00–2:00. Mở sơ đồ đăng nhập, chỉ JWT ở gateway và admin_api. Không trình chiếu token hoặc mật khẩu.
- 2:00–3:15. Thử khoảng trắng rồi phân tích câu tai nghe. Giải thích hai ngưỡng MIXED.
- 3:15–4:45. Tải tệp mẫu và mở Chi tiết. Chỉ đường từ S3 tới worker ở Hình 4.2–4.3.
- 4:45–5:45. Gửi tệp thiếu text. Phân biệt sửa tệp với retry FAILED. Đối chiếu lô đầu vẫn đủ 10.
- 5:45–7:00. Lọc và gắn cờ như kịch bản ngắn. Giải thích vì sao không dùng tìm toàn bảng.
- 7:00–8:00. Đọc tỷ lệ, chọn khoảng ngày và đổi nhãn cụm từ. Chỉ rõ chỉ số nào thay đổi.
- 8:00–9:10. Chạy python -m pytest backend/tests -k 'stale_retry or flow_b' -q. Mở _reset_for_retry, chỉ điều kiện chống ghi đè.
- 9:10–10:00. Nêu hạn chế NLP, chi phí chưa đo, kế hoạch xác minh AWS. Đăng xuất.

## Nếu mất mạng

Chạy pytest với thư viện đã cài và mở ảnh U1–U6 theo thứ tự. Nếu cần tương tác trực tiếp, khởi động VITE_USE_MOCK=true npm run dev trong frontend và công bố dữ liệu dựng sẵn. Không dùng kết quả mock.js để minh chứng Lambda hoặc tỷ lệ 3/11. Khi Cloud lỗi giữa lô, giữ mã lô, kiểm tra lịch sử trước khi thử lại.
