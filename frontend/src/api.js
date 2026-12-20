import { config } from './config';
import { getIdToken } from './auth';
import { errText } from './labels';
import { mockRequest } from './mock';

export class ApiError extends Error {
  constructor(status, body) {
    super(errText(body?.error) || body?.message || `HTTP ${status}`);
    this.status = status;
    this.body = body;
  }
}

let onUnauthorized = () => {};
export function setUnauthorizedHandler(fn) { onUnauthorized = fn; }

async function request(method, path, { query, body } = {}) {
  if (config.useMock) return mockRequest(method, path, { query, body });
  const token = await getIdToken();
  if (!token) { onUnauthorized(); throw new ApiError(401, { message: 'Chưa đăng nhập' }); }
  const qs = query
    ? '?' + new URLSearchParams(Object.entries(query).filter(([, v]) => v !== '' && v != null)).toString()
    : '';
  const res = await fetch(`${config.apiBase}${path}${qs}`, {
    method,
    headers: { Authorization: `Bearer ${token}`, ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch { /* body rỗng */ }
  if ((res.status === 401 || (res.status === 403 && data?.error === 'ADMIN_REQUIRED'))
      && token === await getIdToken()) onUnauthorized(res.status);
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

// ---- Reviews (luồng A) ----
export const analyzeReview = (payload) => request('POST', '/reviews', { body: { language: 'en', ...payload } });
export const listReviews = (query) => request('GET', '/reviews', { query });
export const getReview = (id) => request('GET', `/reviews/${id}`);
export const retryReview = (id) => request('POST', `/reviews/${id}/retry`);
export const setNeedsReview = (id, needsReview) => request('PATCH', `/reviews/${id}`, { body: { needsReview } });

// ---- Imports (luồng B) ----
export const createImport = (fileName, fileSize) => request('POST', '/imports', { body: { fileName, fileSize } });
export const listImports = (cursor) => request('GET', '/imports', { query: { cursor } });
export const getImport = (id) => request('GET', `/imports/${id}`);
export const retryFailed = (id, cursor) => request('POST', `/imports/${id}/retry-failed`, { query: { cursor } });

/**
 * Upload thẳng lên S3 bằng presigned POST (không qua API Gateway/Lambda).
 * `presigned` = { url, fields }. File PHẢI là field cuối cùng trong FormData.
 */
export async function uploadToS3(presigned, file) {
  if (config.useMock) return; // chế độ mock: bỏ qua upload thật
  const form = new FormData();
  Object.entries(presigned.fields || {}).forEach(([k, v]) => form.append(k, v));
  form.append('file', file);
  const res = await fetch(presigned.url, { method: 'POST', body: form });
  if (!res.ok) {
    throw new Error(`S3 từ chối file (HTTP ${res.status}). Vui lòng tạo lượt tải lên mới.`);
  }
}

// ---- Dashboard (chỉ đọc DynamoDB, không gọi AI) ----
export const getSummary = () => request('GET', '/dashboard/summary');
export const getTimeseries = (from, to) => request('GET', '/dashboard/timeseries', { query: { from, to } });
export const getKeyphrases = (sentiment) => request('GET', '/dashboard/keyphrases', { query: { sentiment } });
