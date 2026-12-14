import React from 'react';
import { SENTIMENT_LABEL, SENTIMENT_COLOR, STATUS_LABEL, REASON_LABEL, confidenceBand } from './labels';

export function SentimentBadge({ value }) {
  if (!value) return <span className="muted">-</span>;
  return (
    <span className="badge" style={{ background: SENTIMENT_COLOR[value] }}>
      {SENTIMENT_LABEL[value] || value}
    </span>
  );
}

export function StatusBadge({ value }) {
  return <span className={`pill status-${value}`}>{STATUS_LABEL[value] || value}</span>;
}

export function Confidence({ scores, sentiment }) {
  if (!scores || !sentiment) return null;
  const top = scores[sentiment.toLowerCase()];
  const tip = Object.entries(scores).map(([k, v]) => `${k}: ${(v * 100).toFixed(1)}%`).join('\n');
  return <span title={tip}>{confidenceBand(top)} ({top != null ? (top * 100).toFixed(0) + '%' : '-'})</span>;
}

export function Reasons({ reasons }) {
  if (!reasons?.length) return null;
  return (
    <span>
      {reasons.map((r) => <span key={r} className="pill warn">{REASON_LABEL[r] || r}</span>)}
    </span>
  );
}

export function KeyPhrases({ items }) {
  if (!items?.length) return <span className="muted">Không có</span>;
  // Hiển thị nguyên văn tiếng Anh kèm điểm tin cậy, không dịch (mục 8.3)
  return (
    <span>
      {items.map((k) => (
        <span key={k.text} className="pill" title={`score ${(k.score * 100).toFixed(0)}%`}>{k.text}</span>
      ))}
    </span>
  );
}

export function ErrorBox({ error }) {
  if (!error) return null;
  return <div className="alert error">{error.message || String(error)}</div>;
}
