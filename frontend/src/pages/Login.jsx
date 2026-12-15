import React, { useState } from 'react';
import { login, completeNewPassword } from '../auth';
import { config } from '../config';

export default function Login({ onLoggedIn }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [needNew, setNeedNew] = useState(false);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setErr(''); setBusy(true);
    try {
      if (needNew) {
        await completeNewPassword(newPassword);
        onLoggedIn();
      } else {
        const r = await login(username.trim(), password);
        if (r.status === 'NEW_PASSWORD_REQUIRED') setNeedNew(true);
        else onLoggedIn();
      }
    } catch (ex) {
      setErr(ex.message || 'Đăng nhập thất bại');
    } finally { setBusy(false); }
  }

  return (
    <div className="center">
      <form className="card login" onSubmit={submit}>
        <h2>Đăng nhập quản trị</h2>
        {config.useMock && <div className="alert">Chế độ dữ liệu mẫu (mock): nhập tên bất kỳ, không cần mật khẩu thật.</div>}
        {!needNew ? (
          <>
            <label>Tên đăng nhập / Email
              <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus required />
            </label>
            <label>Mật khẩu
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            </label>
          </>
        ) : (
          <label>Đặt mật khẩu mới (lần đăng nhập đầu tiên)
            <input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} minLength={8} required />
          </label>
        )}
        {err && <div className="alert error">{err}</div>}
        <button className="btn primary" disabled={busy}>{busy ? 'Đang xử lý…' : needNew ? 'Đổi mật khẩu' : 'Đăng nhập'}</button>
      </form>
    </div>
  );
}
