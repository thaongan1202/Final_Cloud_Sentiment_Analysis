export const config = {
  apiBase: (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, ''),
  userPoolId: import.meta.env.VITE_COGNITO_USER_POOL_ID,
  clientId: import.meta.env.VITE_COGNITO_CLIENT_ID,
  region: import.meta.env.VITE_AWS_REGION || 'ap-southeast-2',
  maxFileBytes: Number(import.meta.env.VITE_MAX_FILE_BYTES || 10 * 1024 * 1024), // khớp MAX_FILE_BYTES (ADR-01)
  maxRows: Number(import.meta.env.VITE_MAX_ROWS || 10000),
  maxChars: Number(import.meta.env.VITE_MAX_CHARS || 1000),
  useMock: import.meta.env.VITE_USE_MOCK === 'true', // chạy UI với dữ liệu giả, không cần backend
  pollMs: 3000, // mục 6.3: polling vài giây, không dùng WebSocket
  pollTimeoutMs: 15 * 60 * 1000, // ngừng polling sau 15 phút nếu import không đổi trạng thái
};
