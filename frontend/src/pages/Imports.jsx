import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createImport, uploadToS3, listImports, getImport, retryFailed } from '../api';
import { config } from '../config';
import { StatusBadge, ErrorBox } from '../components';
import { fmtDate, errText } from '../labels';

const ACTIVE = ['CREATED', 'PARSING', 'PROCESSING'];

function Progress({ imp }) {
  const done = (imp.processed || 0) + (imp.failed || 0);
  const total = imp.validRows ?? imp.totalRows ?? 0;
  const p = total ? Math.min(100, Math.round((done / total) * 100)) : 0;
  return (
    <div>
      <div className="bar"><div style={{ width: `${p}%` }} /></div>
      <div className="muted small">{done}/{total} dòng hợp lệ ({p}%) · thành công {imp.processed || 0} · lỗi {imp.failed || 0} · không hợp lệ {imp.invalidRows || 0}</div>
    </div>
  );
}

export default function Imports() {
  const [file, setFile] = useState(null);
  const [fileErr, setFileErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [list, setList] = useState([]);
  const [selected, setSelected] = useState(null); // chi tiết import đang theo dõi
  const timer = useRef(null);
  const fileInputRef = useRef(null);

  const watcher = useRef(0);
  const listing = useRef(0);
  const [cursor, setCursor] = useState(null);
  const [retrying, setRetrying] = useState(false);
  const [notice, setNotice] = useState('');

  const refreshList = useCallback(async (next) => {
    const version = ++listing.current;
    try {
      const result = await listImports(next);
      if (version !== listing.current) return;
      const rows = result.items || result;
      setList((old) => next ? old.concat(rows) : rows);
      setCursor(result.nextCursor || null);
    } catch (ex) { if (version === listing.current) setError(ex); }
  }, []);

  const watch = useCallback((id, message = '') => {
    const version = ++watcher.current;
    clearTimeout(timer.current);
    setError(null);
    setNotice(message);
    setSelected(null);
    const started = Date.now();
    const tick = async () => {
      try {
        const d = await getImport(id);
        if (version !== watcher.current) return;
        setSelected(d);
        if (!ACTIVE.includes(d.status)) { refreshList(); return; }
        if (Date.now() - started > config.pollTimeoutMs) {
          setNotice('Đã tạm dừng tự cập nhật. Chọn Chi tiết để tiếp tục theo dõi.');
          return;
        }
        timer.current = setTimeout(tick, config.pollMs);
      } catch (ex) { if (version === watcher.current) setError(ex); }
    };
    tick();
  }, [refreshList]);

  useEffect(() => {
    refreshList();
    return () => { ++listing.current; ++watcher.current; clearTimeout(timer.current); };
  }, [refreshList]);

  function pick(e) {
    const f = e.target.files[0];
    setFileErr(''); setFile(null);
    if (!f) return;
    if (!/\.csv$/i.test(f.name)) return setFileErr('Chỉ nhận file .csv');
    if (!f.size) return setFileErr('File CSV rỗng.');
    if (f.size > config.maxFileBytes) return setFileErr(`File vượt giới hạn ${(config.maxFileBytes / 1048576).toFixed(0)} MB`);
    setFile(f);
  }

  async function upload() {
    setBusy(true); setError(null);
    try {
      const created = await createImport(file.name, file.size);
      const presigned = created.upload || created.presignedPost;
      await uploadToS3(presigned, file);
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
      watch(created.importId);
      refreshList();
    } catch (ex) { setError(ex); } finally { setBusy(false); }
  }

  async function retry(id) {
    const version = ++watcher.current;
    clearTimeout(timer.current);
    setError(null);
    setRetrying(true);
    let next;
    let count = 0;
    try {
      do {
        const result = await retryFailed(id, next);
        if (version !== watcher.current) return;
        count += result.requeued || 0;
        next = result.nextCursor;
        setNotice(`Đã gửi lại ${count} dòng.`);
      } while (next);
      watch(id, `Đã gửi lại ${count} dòng.`);
    } catch (ex) {
      if (version === watcher.current) { watch(id); setError(ex); }
    } finally { setRetrying(false); }
  }

  return (
    <div>
      <h2>Import CSV (luồng B)</h2>
      <div className="card">
        <p className="muted small">
          Cột bắt buộc: <code>text</code>. Tuỳ chọn: <code>productId, productName, rating (1-5), created_at (YYYY-MM-DD), language</code>. Ngày lọc/biểu đồ lấy theo <code>created_at</code>.
          Tối đa {config.maxRows.toLocaleString('vi-VN')} dòng, {(config.maxFileBytes / 1048576).toFixed(0)} MB, mã hóa UTF-8, bình luận ≤ {config.maxChars} ký tự, tiếng Anh (cột <code>language</code> nếu có phải là <code>en</code>).
        </p>
        <input ref={fileInputRef} type="file" accept=".csv,text/csv" onChange={pick} />
        {fileErr && <div className="alert error">{fileErr}</div>}
        <button className="btn primary" disabled={!file || busy || retrying} onClick={upload}>{busy ? 'Đang tải lên…' : 'Tải lên & phân tích'}</button>
      </div>
      <ErrorBox error={error} />
      {notice && <p role="status">{notice}</p>}

      {selected && (
        <div className="card">
          <h3>Import {selected.fileName} <StatusBadge value={selected.status} /></h3>
          <Progress imp={selected} />
          {selected.errorSamples?.length > 0 && (
            <details open>
              <summary>Mẫu lỗi ({selected.errorSamples.length})</summary>
              <ul>{selected.errorSamples.map((s, i) => <li key={i}>Dòng {s.row}: {errText(s.error)}</li>)}</ul>
            </details>
          )}
          {selected.failedSamples?.length > 0 && (
            <details>
              <summary>Bình luận phân tích lỗi ({selected.failedSamples.length} mẫu)</summary>
              <ul>{selected.failedSamples.map((s) => <li key={s.reviewId}>Dòng {s.rowNumber}: {s.errorCode}</li>)}</ul>
            </details>
          )}
          {(selected.failed > 0 || selected.status === 'PROCESSING') && (
            <button className="btn" disabled={busy || retrying} onClick={() => retry(selected.importId || selected.id)}>Gửi lại dòng lỗi hoặc còn chờ</button>
          )}
        </div>
      )}

      <div className="card">
        <h3>Lịch sử import <button className="btn ghost" onClick={() => refreshList()}>Làm mới</button></h3>
        <table>
          <thead><tr><th>File</th><th>Trạng thái</th><th>Dòng</th><th>OK / Lỗi</th><th>Tạo lúc</th><th /></tr></thead>
          <tbody>
            {list.map((i) => (
              <tr key={i.importId || i.id}>
                <td>{i.fileName}</td>
                <td><StatusBadge value={i.status} /></td>
                <td>{i.validRows ?? '-'} / {i.totalRows ?? '-'}</td>
                <td>{i.processed ?? 0} / {i.failed ?? 0}</td>
                <td>{fmtDate(i.createdAt)}</td>
                <td><button className="btn ghost" disabled={busy || retrying} onClick={() => watch(i.importId || i.id)}>Chi tiết</button></td>
              </tr>
            ))}
            {!list.length && <tr><td colSpan={6} className="muted">Chưa có import nào.</td></tr>}
          </tbody>
        </table>
        {cursor && <button className="btn" onClick={() => refreshList(cursor)}>Tải thêm</button>}
      </div>
    </div>
  );
}
