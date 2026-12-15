import React, { useState } from 'react';
import { analyzeReview, retryReview, ApiError } from '../api';
import { config } from '../config';
import { SentimentBadge, Confidence, Reasons, KeyPhrases, ErrorBox } from '../components';

export default function Analyze() {
  const [text, setText] = useState('');
  const [productName, setProductName] = useState('');
  const [rating, setRating] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [failedId, setFailedId] = useState(null);
  const [error, setError] = useState(null);

  async function submit(e) {
    e.preventDefault();
    setBusy(true); setError(null); setResult(null); setFailedId(null);
    try {
      const r = await analyzeReview({ text: text.trim(), productName: productName.trim() || undefined, rating: rating ? Number(rating) : undefined });
      setResult(r.review || r);
    } catch (ex) {
      // 502: phân tích NLP lỗi -> BE đã ghi FAILED và trả reviewId (mục 6.1)
      if (ex instanceof ApiError && ex.status === 502 && ex.body?.reviewId) setFailedId(ex.body.reviewId);
      setError(ex);
    } finally { setBusy(false); }
  }

  async function retry() {
    setBusy(true); setError(null);
    try {
      const r = await retryReview(failedId);
      setResult(r.review || r); setFailedId(null);
    } catch (ex) { setError(ex); } finally { setBusy(false); }
  }

  const len = text.length;
  return (
    <div>
      <h2>Phân tích một bình luận (luồng A)</h2>
      <form className="card" onSubmit={submit}>
        <label>Bình luận (tiếng Anh)
          <textarea rows={5} value={text} maxLength={config.maxChars} required
            placeholder="e.g. The battery life is great but the screen scratches easily."
            onChange={(e) => setText(e.target.value)} />
        </label>
        <div className="muted small">{len}/{config.maxChars} ký tự. Chỉ nhận tiếng Anh. Không nhập thông tin cá nhân (hệ thống không tự che PII).</div>
        <label>Tên sản phẩm (tuỳ chọn)
          <input value={productName} onChange={(e) => setProductName(e.target.value)} />
        </label>
        <label>Số sao (tuỳ chọn, dùng để gắn cờ nếu mâu thuẫn với cảm xúc)
          <select value={rating} onChange={(e) => setRating(e.target.value)}>
            <option value="">Không có</option>
            {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n} sao</option>)}
          </select>
        </label>
        <button className="btn primary" disabled={busy || !text.trim()}>{busy ? 'Đang phân tích…' : 'Phân tích'}</button>
      </form>

      <ErrorBox error={error} />
      {failedId && <button className="btn" onClick={retry} disabled={busy}>Thử lại (reviewId {failedId})</button>}

      {result && (
        <div className="card">
          <h3>Kết quả</h3>
          <p className="quote">{result.textOriginal || text}</p>
          <p>Cảm xúc: <SentimentBadge value={result.sentiment} /> &nbsp; Độ tin cậy: <Confidence scores={result.scores} sentiment={result.sentiment} /></p>
          <p>Từ khóa: <KeyPhrases items={result.keyPhrases} /></p>
          {result.needsReview && <p>Cần kiểm tra: <Reasons reasons={result.reviewReasons} /></p>}
          <p className="muted small">reviewId: {result.reviewId || result.id}</p>
        </div>
      )}
    </div>
  );
}
