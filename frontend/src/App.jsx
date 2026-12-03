import React, { useState } from 'react';

const CONFIG = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || '',
  region: import.meta.env.VITE_AWS_REGION || 'ap-southeast-2',
  userPoolId: import.meta.env.VITE_COGNITO_USER_POOL_ID || '',
  clientId: import.meta.env.VITE_COGNITO_CLIENT_ID || '',
};

export default function App() {
  const [activeTab, setActiveTab] = useState('single');

  return (
    <div style={{ fontFamily: 'system-ui, sans-serif', maxWidth: 960, margin: '2rem auto', padding: '0 1rem' }}>
      <h1>Hệ thống Phân tích Cảm xúc Phản hồi Khách hàng</h1>
      <p style={{ color: '#555' }}>
        Khung khởi tạo Frontend (React + Vite) · Region: <code>{CONFIG.region}</code> · API:{' '}
        <code>{CONFIG.apiBaseUrl || 'Chưa cấu hình VITE_API_BASE_URL'}</code>
      </p>

      <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.5rem' }}>
        <button onClick={() => setActiveTab('single')}>Nhập 1 bình luận (Luồng A)</button>
        <button onClick={() => setActiveTab('csv')}>Upload CSV (Luồng B)</button>
        <button onClick={() => setActiveTab('dashboard')}>Dashboard thống kê</button>
        <button onClick={() => setActiveTab('reviews')}>Danh sách bình luận</button>
      </div>

      <div style={{ border: '1px solid #ddd', borderRadius: 8, padding: '1.25rem' }}>
        {activeTab === 'single' && (
          <div>
            <h2>Phân tích 1 bình luận tiếng Anh</h2>
            <p>M4 kết nối form này tới <code>POST /reviews</code> kèm Cognito JWT.</p>
          </div>
        )}
        {activeTab === 'csv' && (
          <div>
            <h2>Upload file CSV hàng loạt</h2>
            <p>M4 gọi <code>POST /imports</code> lấy presigned POST, upload thẳng lên S3 và poll <code>GET /imports/:id</code>.</p>
          </div>
        )}
        {activeTab === 'dashboard' && (
          <div>
            <h2>Dashboard mức độ hài lòng (4 nhãn)</h2>
            <p>M4 gọi <code>GET /dashboard/summary</code>, <code>/dashboard/timeseries</code>, <code>/dashboard/keyphrases</code>.</p>
          </div>
        )}
        {activeTab === 'reviews' && (
          <div>
            <h2>Danh sách &amp; Lọc bình luận</h2>
            <p>M4 gọi <code>GET /reviews</code> theo nhãn, tháng, tìm kiếm <code>q</code> và cờ <code>needsReview</code>.</p>
          </div>
        )}
      </div>
    </div>
  );
}
