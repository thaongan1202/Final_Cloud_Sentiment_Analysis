// Chế độ dữ liệu mẫu (VITE_USE_MOCK=true): chạy giao diện KHÔNG cần backend/Cognito.
// Dùng để làm UI song song với backend (X6), chụp ảnh cho báo cáo, và làm phương án dự phòng khi demo.
// KHÔNG dùng số liệu ở đây trong báo cáo như số đo thật.
import { SENTIMENTS } from './labels';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const day = (offset) => new Date(Date.now() - offset * 864e5).toISOString();

const SAMPLE = [
  ['The battery life is amazing and the screen is gorgeous.', 'POSITIVE', ['battery life', 'the screen']],
  ['Terrible quality. It stopped working after two days.', 'NEGATIVE', ['terrible quality', 'two days']],
  ['It is okay. Does what it says, nothing special.', 'NEUTRAL', []],
  ['Great sound, but the ear cushions are uncomfortable.', 'MIXED', ['great sound', 'the ear cushions']],
  ['Fast delivery, however the charger is missing.', 'MIXED', ['fast delivery', 'the charger']],
  ['Worst purchase ever. Complete waste of money.', 'NEGATIVE', ['worst purchase', 'waste of money']],
  ['Love it! Best purchase this year.', 'POSITIVE', ['best purchase']],
  ['meh', 'NEUTRAL', []],
];

function scoresFor(s) {
  const base = { positive: 0.05, negative: 0.05, neutral: 0.05, mixed: 0.05 };
  base[s.toLowerCase()] = s === 'MIXED' ? 0.62 : 0.85;
  return base;
}

function makeReview(text, sentiment, phrases, i) {
  const reasons = [];
  if (sentiment === 'MIXED') reasons.push('MIXED_SENTIMENT');
  if (text.length < 10) reasons.push('VERY_SHORT_TEXT');
  return {
    reviewId: `mock-${i}`, textOriginal: text, sentiment, status: 'DONE',
    scores: scoresFor(sentiment), keyPhrases: phrases.map((t) => ({ text: t, score: 0.95 })),
    needsReview: reasons.length > 0, reviewReasons: reasons, createdAt: day(i % 20),
  };
}

const db = {
  reviews: Array.from({ length: 40 }, (_, i) => { const [t, s, p] = SAMPLE[i % SAMPLE.length]; return makeReview(t, s, p, i); }),
  imports: [{ importId: 'imp-demo', fileName: 'sample_reviews_100.csv', status: 'COMPLETED', totalRows: 100, validRows: 98, invalidRows: 2, processed: 98, failed: 0, errorSamples: [{ row: 12, error: 'EMPTY_TEXT' }, { row: 57, error: 'TEXT_TOO_LONG' }], createdAt: day(2) }],
};

function guessSentiment(text) {
  const t = text.toLowerCase();
  const pos = /(great|good|love|amazing|excellent|best)/.test(t);
  const neg = /(bad|terrible|worst|broken|uncomfortable|missing|loud|hate)/.test(t);
  if (pos && neg) return 'MIXED';
  if (pos) return 'POSITIVE';
  if (neg) return 'NEGATIVE';
  return 'NEUTRAL';
}

function summary() {
  const done = db.reviews.filter((r) => r.status === 'DONE');
  const out = { total: done.length, failed: db.reviews.length - done.length };
  SENTIMENTS.forEach((s) => { out[s.toLowerCase()] = done.filter((r) => r.sentiment === s).length; });
  return out;
}

export async function mockRequest(method, path, { query = {}, body } = {}) {
  await sleep(300);
  const q = Object.fromEntries(Object.entries(query).filter(([, v]) => v !== '' && v != null));

  if (method === 'POST' && path === '/reviews') {
    const s = guessSentiment(body.text);
    const words = body.text.toLowerCase().match(/[a-z]{4,}/g) || [];
    const r = makeReview(body.text, s, words.slice(0, 3), db.reviews.length);
    r.createdAt = new Date().toISOString();
    db.reviews.unshift(r);
    return r;
  }
  if (method === 'GET' && path === '/reviews') {
    let items = db.reviews;
    if (q.sentiment) items = items.filter((r) => r.sentiment === q.sentiment);
    if (q.month) items = items.filter((r) => r.createdAt.slice(0, 7) === q.month);
    if (q.q) items = items.filter((r) => r.textOriginal.toLowerCase().includes(q.q));
    if (q.needsReview === 'true') items = items.filter((r) => r.needsReview);
    return { items: items.map((x) => ({ ...x })), nextCursor: null };
  }
  let m;
  if ((m = path.match(/^\/reviews\/([^/]+)$/)) && method === 'PATCH') {
    const r = db.reviews.find((x) => x.reviewId === m[1]);
    r.needsReview = body.needsReview;
    return { ...r };
  }
  if ((m = path.match(/^\/reviews\/([^/]+)\/retry$/))) {
    const r = db.reviews.find((x) => x.reviewId === m[1]); r.status = 'DONE'; return { ...r };
  }
  if (method === 'POST' && path === '/imports') {
    const imp = { importId: `imp-${Date.now()}`, fileName: body.fileName, status: 'CREATED', totalRows: 10, validRows: 0, invalidRows: 0, processed: 0, failed: 0, errorSamples: [], createdAt: new Date().toISOString(), _t0: Date.now() };
    db.imports.unshift(imp);
    return { importId: imp.importId, upload: { url: 'mock://s3', fields: {} } };
  }
  if (method === 'GET' && path === '/imports') return { items: db.imports.map((x) => ({ ...x })) };
  if ((m = path.match(/^\/imports\/([^/]+)$/))) {
    const imp = db.imports.find((x) => x.importId === m[1]);
    if (imp._t0) { // giả lập tiến độ: CREATED -> PROCESSING -> COMPLETED trong ~12 giây
      const sec = (Date.now() - imp._t0) / 1000;
      imp.validRows = 9; imp.invalidRows = 1; imp.errorSamples = [{ row: 9, error: 'EMPTY_TEXT' }];
      imp.processed = Math.min(9, Math.floor(sec / 1.3));
      imp.status = sec < 2 ? 'CREATED' : imp.processed < 9 ? 'PROCESSING' : 'COMPLETED';
    }
    return { ...imp }; // trả bản sao để React nhận ra thay đổi
  }
  if ((m = path.match(/^\/imports\/([^/]+)\/retry-failed$/))) return { ok: true };
  if (path === '/dashboard/summary') return summary();
  if (path === '/dashboard/timeseries') {
    const days = {};
    db.reviews.forEach((r) => {
      const d = r.createdAt.slice(0, 10);
      days[d] = days[d] || { date: d, total: 0, positive: 0, negative: 0, neutral: 0, mixed: 0 };
      days[d].total++; days[d][r.sentiment.toLowerCase()]++;
    });
    return { items: Object.values(days).sort((a, b) => a.date.localeCompare(b.date)) };
  }
  if (path === '/dashboard/keyphrases') {
    const c = {};
    db.reviews.filter((r) => r.sentiment === q.sentiment).forEach((r) => r.keyPhrases.forEach((k) => { c[k.text] = (c[k.text] || 0) + 1; }));
    return { items: Object.entries(c).map(([phrase, count]) => ({ phrase, count })).sort((a, b) => b.count - a.count) };
  }
  throw new Error(`Mock chưa hỗ trợ ${method} ${path}`);
}
