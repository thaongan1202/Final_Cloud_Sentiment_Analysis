import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: { port: 5173 }, // khớp ALLOWED_ORIGIN http://localhost:5173 (mục 9.5)
  define: { global: 'window' }, // amazon-cognito-identity-js cần biến global
});
