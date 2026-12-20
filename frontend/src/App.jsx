import React, { useEffect, useState } from 'react';
import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { getIdToken, logout, currentUsername } from './auth';
import { setUnauthorizedHandler } from './api';
import Login from './pages/Login';
import Analyze from './pages/Analyze';
import Imports from './pages/Imports';
import Reviews from './pages/Reviews';

const Dashboard = React.lazy(() => import('./pages/Dashboard'));

export default function App() {
  const [authed, setAuthed] = useState(null); // null = đang kiểm tra
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    getIdToken().then((t) => { if (active) setAuthed(!!t); });
    setUnauthorizedHandler((status) => {
      logout();
      setAuthed(status === 403 ? 'denied' : false);
    });
    return () => { active = false; setUnauthorizedHandler(() => {}); };
  }, []);

  if (authed === null) return <div className="center muted">Đang tải…</div>;
  if (authed === 'denied') return (
    <div className="center">
      <section className="card login" role="alert">
        <h2>Không có quyền quản trị</h2>
        <p>Tài khoản này chưa thuộc nhóm quản trị. Phiên đăng nhập đã kết thúc.</p>
        <button className="btn primary" onClick={() => setAuthed(false)}>Đăng nhập tài khoản khác</button>
      </section>
    </div>
  );
  if (!authed) return <Login onLoggedIn={() => { setAuthed(true); navigate('/'); }} />;

  return (
    <div className="layout">
      <header className="topbar">
        <strong>Customer Feedback Sentiment</strong>
        <nav>
          <NavLink to="/" end>Dashboard</NavLink>
          <NavLink to="/analyze">Phân tích 1 bình luận</NavLink>
          <NavLink to="/imports">Import CSV</NavLink>
          <NavLink to="/reviews">Bình luận</NavLink>
        </nav>
        <span className="spacer" />
        <span className="muted">{currentUsername()}</span>
        <button className="btn ghost" onClick={() => { logout(); setAuthed(false); }}>Đăng xuất</button>
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<React.Suspense fallback={<p>Đang tải biểu đồ…</p>}><Dashboard /></React.Suspense>} />
          <Route path="/analyze" element={<Analyze />} />
          <Route path="/imports" element={<Imports />} />
          <Route path="/reviews" element={<Reviews />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
