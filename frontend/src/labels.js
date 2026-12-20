// Nhãn hiển thị tiếng Việt (mục 8.3) cho 4 nhãn (VADER ánh xạ sang 4 nhãn, ADR-01)
export const SENTIMENTS = ['POSITIVE', 'NEGATIVE', 'NEUTRAL', 'MIXED'];

export const SENTIMENT_LABEL = {
  POSITIVE: 'Tích cực',
  NEGATIVE: 'Tiêu cực',
  NEUTRAL: 'Trung tính',
  MIXED: 'Hỗn hợp',
};

export const SENTIMENT_COLOR = {
  POSITIVE: '#2e9e5b',
  NEGATIVE: '#d64545',
  NEUTRAL: '#8a94a6',
  MIXED: '#e0a030',
};

export const STATUS_LABEL = {
  PENDING: 'Chờ xử lý',
  PROCESSING: 'Đang xử lý',
  DONE: 'Hoàn tất',
  FAILED: 'Lỗi',
  CREATED: 'Đã tạo',
  PARSING: 'Đang đọc file',
  COMPLETED: 'Hoàn tất',
  COMPLETED_WITH_ERRORS: 'Hoàn tất (có lỗi)',
};

// Mã lý do needsReview khớp backend/layers/common/common/text_utils.py (compute_needs_review)
export const REASON_LABEL = {
  SUSPECTED_IRONY: 'Có dấu hiệu mỉa mai',
  MIXED_SENTIMENT: 'Nhãn hỗn hợp',
  LOW_CONFIDENCE: 'Độ tin cậy thấp',
  VERY_SHORT_TEXT: 'Văn bản quá ngắn',
  SUSPECTED_NON_ENGLISH: 'Nghi không phải tiếng Anh',
  RATING_CONFLICT: 'Mâu thuẫn với số sao',
  MANUAL: 'Gắn cờ thủ công',
};

// Mã lỗi backend trả về -> thông báo tiếng Việt
export const ERROR_MESSAGE = {
  ADMIN_REQUIRED: 'Tài khoản chưa thuộc nhóm quản trị.',
  SAVE_UNCONFIRMED: 'Chưa xác nhận lưu được dữ liệu. Kiểm tra danh sách trước khi gửi lại.',
  QUEUE_RETRY_NEEDED: 'Chưa gửi hết các dòng. Hãy thử lại các dòng còn chờ.',
  EXTRA_COLUMNS: 'Dư cột. Đặt nội dung có dấu phẩy trong dấu ngoặc kép.',
  INVALID_PRODUCT: 'Mã và tên sản phẩm phải là văn bản, mỗi mục tối đa 512 ký tự.',
  INVALID_CSV_HEADERS: 'Tên cột CSV bị trống hoặc trùng. Mỗi cột cần có tên riêng.',
  INVALID_FILE_NAME: 'Tên tệp không hợp lệ. Đổi tên tệp rồi tải lại.',
  INVALID_CURSOR: 'Trang dữ liệu đã thay đổi. Hãy làm mới danh sách.',
  INVALID_QUERY: 'Kiểm tra lại bộ lọc và khoảng ngày.',
  INVALID_CSV: 'Cấu trúc CSV không hợp lệ.',
  INVALID_DATE: 'Ngày không hợp lệ. Dùng YYYY-MM-DD.',
  EMPTY_TEXT: 'Bình luận đang trống.',
  TEXT_TOO_LONG: 'Bình luận vượt quá số ký tự cho phép.',
  UNSUPPORTED_LANGUAGE: 'Chỉ hỗ trợ bình luận tiếng Anh.',
  INVALID_RATING: 'Số sao không hợp lệ (chỉ nhận từ 1 đến 5).',
  ANALYSIS_FAILED: 'Phân tích thất bại, bình luận đã được lưu ở trạng thái lỗi. Bạn có thể thử lại.',
  RETRY_FAILED: 'Thử lại thất bại.',
  ONLY_FAILED_REVIEW_CAN_RETRY: 'Chỉ bình luận lỗi mới thử lại được.',
  ONLY_CSV_ALLOWED: 'Chỉ nhận file .csv.',
  FILE_SIZE_OUT_OF_RANGE: 'Kích thước file không hợp lệ (quá lớn hoặc rỗng).',
  INVALID_UTF8_ENCODING: 'File không phải UTF-8 (hãy lưu lại ở dạng CSV UTF-8).',
  EMPTY_CSV: 'File CSV rỗng.',
  MISSING_REQUIRED_COLUMN_TEXT: 'Thiếu cột bắt buộc "text".',
  DUPLICATE_COLUMN_NAMES: 'File CSV có tên cột bị trùng (ví dụ hai cột "text").',
  MAX_ROWS_EXCEEDED: 'File vượt quá số dòng tối đa.',
  REVIEW_NOT_FOUND: 'Không tìm thấy bình luận.',
  IMPORT_NOT_FOUND: 'Không tìm thấy import.',
};
export const errText = (code) => ERROR_MESSAGE[code] || code;

/** Dải tin cậy (cao/trung bình/thấp) từ điểm cao nhất — ngưỡng hiển thị, không phải ngưỡng needsReview. */
export function confidenceBand(score) {
  if (score == null) return '-';
  if (score >= 0.8) return 'Cao';
  if (score >= 0.6) return 'Trung bình';
  return 'Thấp';
}

export const pct = (n, d) => (d ? ((n / d) * 100).toFixed(1) + '%' : '0%');
export const fmtDate = (s) => {
  if (!s) return '-';
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s.split('-').reverse().join('/');
  return new Date(s).toLocaleString('vi-VN');
};
