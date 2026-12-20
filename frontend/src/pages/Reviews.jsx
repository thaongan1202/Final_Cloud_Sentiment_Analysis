import React, { useCallback, useEffect, useRef, useState } from 'react';
import { listReviews, setNeedsReview, retryReview } from '../api';
import { SENTIMENTS, SENTIMENT_LABEL, fmtDate } from '../labels';
import { SentimentBadge, StatusBadge, Confidence, Reasons, KeyPhrases, ErrorBox } from '../components';

const thisMonth = () => new Date().toISOString().slice(0, 7);
// Ngày cuối tháng thật (tránh gửi 2026-02-31 – ngày không tồn tại)
const lastDay = (ym) => { const [y, m] = ym.split('-').map(Number); return `${ym}-${String(new Date(y, m, 0).getDate()).padStart(2, '0')}`; };

export default function Reviews() {
  const [filters, setFilters] = useState({ sentiment: '', month: thisMonth(), q: '', needsReview: false });
  const [debouncedQ, setDebouncedQ] = useState('');
  const [items, setItems] = useState([]);
  const [cursor, setCursor] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!filters.q) { setDebouncedQ(''); return; }
    const t = setTimeout(() => setDebouncedQ(filters.q), 300);
    return () => clearTimeout(t);
  }, [filters.q]);

  const requestId = useRef(0);
  const load = useCallback(async (reset, cur) => {
    const id = ++requestId.current;
    setLoading(true); setError(null);
    try {
      // Backend: có sentiment -> query GSI1 theo khoảng from/to; không có -> GSI2 theo month
      const range = filters.sentiment && filters.month
        ? { from: `${filters.month}-01`, to: lastDay(filters.month) } : {};
      const r = await listReviews({
        sentiment: filters.sentiment,
        month: filters.month,
        ...range,
        q: debouncedQ.trim().toLowerCase(),
        needsReview: filters.needsReview ? 'true' : '',
        cursor: reset ? '' : cur,
      });
      if (id !== requestId.current) return;
      setItems((prev) => (reset ? r.items : [...prev, ...r.items]));
      setCursor(r.nextCursor || null);
    } catch (ex) { if (id === requestId.current) setError(ex); } finally { if (id === requestId.current) setLoading(false); }
  }, [filters.sentiment, filters.month, filters.needsReview, debouncedQ]);

  useEffect(() => { load(true); }, [load]);

  const set = (k) => (e) => setFilters({ ...filters, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });

  async function toggleFlag(r) {
    const id = requestId.current;
    try {
      if (filters.needsReview && r.needsReview) {
        await setNeedsReview(r.reviewId || r.id, false);
        if (id === requestId.current) await load(true);
        return;
      }
      const updated = await setNeedsReview(r.reviewId || r.id, !r.needsReview);
      setItems((arr) => arr.map((x) => ((x.reviewId || x.id) === (r.reviewId || r.id) ? { ...x, ...(updated.review || updated), needsReview: !r.needsReview } : x)));
    } catch (ex) { setError(ex); }
  }

  async function retry(r) {
    const id = requestId.current;
    try { await retryReview(r.reviewId || r.id); if (id === requestId.current) load(true); } catch (ex) { setError(ex); }
  }

  return (
    <div>
      <h2>Danh sách bình luận</h2>
      <div className="card filters">
        <label>Cảm xúc
          <select value={filters.sentiment} onChange={set('sentiment')}>
            <option value="">Tất cả</option>
            {SENTIMENTS.map((s) => <option key={s} value={s}>{SENTIMENT_LABEL[s]}</option>)}
          </select>
        </label>
        <label>Tháng
          <input type="month" value={filters.month} onChange={set('month')} />
        </label>
        <label>Tìm trong nội dung
          <input value={filters.q} onChange={set('q')} placeholder="vd: battery" />
        </label>
        <label className="inline"><input type="checkbox" checked={filters.needsReview} onChange={set('needsReview')} /> Chỉ hiện “cần kiểm tra”</label>
        <button className="btn ghost" type="button" disabled={loading} onClick={() => load(true)}>Làm mới</button>
      </div>
      <p className="muted small">Lọc tháng theo ngày của bình luận (cột created_at trong CSV), không phải ngày import. Tìm kiếm chỉ hỗ trợ chuỗi con trong phạm vi tháng/nhãn đã chọn (giới hạn của DynamoDB, mục 7.4 – AP6).</p>
      <ErrorBox error={error} />

      <table>
        <thead><tr><th>Nội dung (gốc)</th><th>Cảm xúc</th><th>Tin cậy</th><th>Từ khóa</th><th>Cần kiểm tra</th><th>Ngày</th><th /></tr></thead>
        <tbody>
          {items.map((r) => (
            <tr key={r.reviewId || r.id}>
              <td className="wide">{r.textOriginal}{r.status && r.status !== 'DONE' && <> <StatusBadge value={r.status} /></>}</td>
              <td><SentimentBadge value={r.sentiment} /></td>
              <td><Confidence scores={r.scores} sentiment={r.sentiment} /></td>
              <td><KeyPhrases items={r.keyPhrases?.slice(0, 5)} /></td>
              <td>{r.needsReview && <Reasons reasons={r.reviewReasons?.length ? r.reviewReasons : ['MANUAL']} />}</td>
              <td>{fmtDate(r.reviewDate || r.createdAt)}</td>
              <td>
                <button className="btn ghost" onClick={() => toggleFlag(r)}>{r.needsReview ? 'Bỏ cờ' : 'Gắn cờ'}</button>
                {r.status === 'FAILED' && <button className="btn ghost" onClick={() => retry(r)}>Thử lại</button>}
              </td>
            </tr>
          ))}
          {!items.length && !loading && !cursor && <tr><td colSpan={7} className="muted">Không có bình luận phù hợp.</td></tr>}
        </tbody>
      </table>
      {loading && <p className="muted">Đang tải…</p>}
      {cursor && !loading && !items.length && <p>Chưa có kết quả trên các trang đã đọc. Tải thêm để tìm tiếp.</p>}
      {cursor && !loading && <button className="btn" onClick={() => load(false, cursor)}>Tải thêm</button>}
    </div>
  );
}
