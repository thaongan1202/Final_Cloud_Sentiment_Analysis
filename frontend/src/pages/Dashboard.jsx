import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
} from 'recharts';
import { getSummary, getTimeseries, getKeyphrases } from '../api';
import { SENTIMENTS, SENTIMENT_LABEL, SENTIMENT_COLOR, pct } from '../labels';
import { ErrorBox } from '../components';

const isoDay = (d) => d.toISOString().slice(0, 10);

export default function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [series, setSeries] = useState([]);
  const [kpSent, setKpSent] = useState('NEGATIVE');
  const [kp, setKp] = useState([]);
  const [error, setError] = useState(null);
  const [range, setRange] = useState(30);
  const generation = useRef(0);

  const load = useCallback(async () => {
    const id = ++generation.current;
    try {
      const to = new Date(); const from = new Date(Date.now() - (range - 1) * 864e5);
      const [s, t, k] = await Promise.all([
        getSummary(), getTimeseries(isoDay(from), isoDay(to)), getKeyphrases(kpSent),
      ]);
      if (id !== generation.current) return;
      setSummary(s);
      setSeries((t.items || t).map((d) => ({ ...d, date: d.date || d.day })));
      // Chấp nhận cả {phrase, count} (hợp đồng trong README) lẫn {text, count}
      setKp((k.items || k).slice(0, 20).map((x) => ({ text: x.text ?? x.phrase, count: x.count })));
      setError(null);
    } catch (ex) { if (id === generation.current) setError(ex); }
  }, [range, kpSent]);

  // Tự làm mới 10s để thấy dữ liệu thay đổi khi import đang chạy (C10, C12)
  useEffect(() => {
    let timer;
    let active = true;
    async function tick() {
      await load();
      if (active) timer = setTimeout(tick, 10000);
    }
    tick();
    return () => { active = false; ++generation.current; clearTimeout(timer); };
  }, [load]);

  const total = summary?.total || 0; // mẫu số chỉ tính review DONE (mục 7.6)
  const pieData = SENTIMENTS.map((s) => ({ name: SENTIMENT_LABEL[s], key: s, value: summary?.[s.toLowerCase()] || 0 }));
  const attention = (summary?.negative || 0) + (summary?.mixed || 0);

  return (
    <div>
      <h2>Dashboard mức độ hài lòng</h2>
      <ErrorBox error={error} />
      {summary && (
        <>
          <div className="kpis">
            <div className="kpi"><span>Tổng (đã xử lý)</span><b>{total}</b></div>
            <div className="kpi"><span>Tỷ lệ hài lòng</span><b style={{ color: SENTIMENT_COLOR.POSITIVE }}>{pct(summary.positive, total)}</b></div>
            <div className="kpi"><span>Tỷ lệ tiêu cực</span><b style={{ color: SENTIMENT_COLOR.NEGATIVE }}>{pct(summary.negative, total)}</b></div>
            <div className="kpi"><span>Cần chú ý (tiêu cực + hỗn hợp)</span><b style={{ color: SENTIMENT_COLOR.MIXED }}>{pct(attention, total)}</b></div>
            <div className="kpi"><span>Phân tích lỗi</span><b>{summary.failed || 0}</b></div>
          </div>
          <p className="muted small">
            Công thức: hài lòng = Tích cực / Tổng; tiêu cực = Tiêu cực / Tổng; cần chú ý = (Tiêu cực + Hỗn hợp) / Tổng.
            Tổng chỉ tính bình luận đã xử lý (DONE); bình luận lỗi hiển thị riêng.
          </p>
        </>
      )}

      <div className="grid2">
        <div className="card">
          <h3>Tỷ lệ 4 nhãn</h3>
          <ResponsiveContainer width="100%" height={280}>
            <PieChart>
              <Pie isAnimationActive={false} data={pieData} dataKey="value" nameKey="name" outerRadius={100} label>
                {pieData.map((d) => <Cell key={d.key} fill={SENTIMENT_COLOR[d.key]} />)}
              </Pie>
              <Tooltip /><Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="card">
          <h3>Theo ngày
            <select value={range} onChange={(e) => setRange(Number(e.target.value))}>
              <option value={7}>7 ngày</option><option value={30}>30 ngày</option><option value={90}>90 ngày</option>
            </select>
          </h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={series}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="date" /><YAxis allowDecimals={false} />
              <Tooltip /><Legend />
              {SENTIMENTS.map((s) => (
                <Bar isAnimationActive={false} key={s} dataKey={s.toLowerCase()} name={SENTIMENT_LABEL[s]} stackId="a" fill={SENTIMENT_COLOR[s]} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card">
        <h3>Top từ khóa (Key Phrases)
          <select value={kpSent} onChange={(e) => setKpSent(e.target.value)}>
            {SENTIMENTS.map((s) => <option key={s} value={s}>{SENTIMENT_LABEL[s]}</option>)}
          </select>
        </h3>
        <p className="muted small">Cụm từ giữ nguyên tiếng Anh; được gán theo nhãn của cả bình luận nên một cụm trong bình luận tiêu cực chưa chắc là cụm tiêu cực.</p>
        <ResponsiveContainer width="100%" height={Math.max(200, kp.length * 26)}>
          <BarChart data={kp} layout="vertical" margin={{ left: 80 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis type="number" allowDecimals={false} />
            <YAxis type="category" dataKey="text" width={160} />
            <Tooltip />
            <Bar isAnimationActive={false} dataKey="count" name="Số lần" fill={SENTIMENT_COLOR[kpSent]} />
          </BarChart>
        </ResponsiveContainer>
        {!kp.length && <p className="muted">Chưa có từ khóa.</p>}
      </div>
    </div>
  );
}
