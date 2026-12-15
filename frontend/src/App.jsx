import React, { useEffect, useState } from 'react';
import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { getIdToken, logout, currentUsername } from './auth';
import { setUnauthorizedHandler } from './api';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Analyze from './pages/Analyze';
import Imports from './pages/Imports';
import Reviews from './pages/Reviews';

export default function App() {
  const [authed, setAuthed] = useState(null); // null = đang kiểm tra
  const navigate = useNavigate();

  useEffect(() => {
    getIdToken().then((t) => setAuthed(!!t));
    setUnauthorizedHandler(() => setAuthed(false)); // token hết hạn/401 -> về trang đăng nhập
  }, []);

  if (authed === null) return <div className="center muted">Đang tải…</div>;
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
          <Route path="/" element={<Dashboard />} />
          <Route path="/analyze" element={<Analyze />} />
          <Route path="/imports" element={<Imports />} />
          <Route path="/reviews" element={<Reviews />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
