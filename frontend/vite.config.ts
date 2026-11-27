import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The dev server (port 5174) proxies REST + WebSocket traffic to THIS
// project's backend on :8001. Inside Docker Compose, set API_TARGET.
const apiTarget = process.env.API_TARGET || 'http://127.0.0.1:8001';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true,
      },
      '/ws': {
        target: apiTarget,
        ws: true,
        changeOrigin: true,
      },
    },
  },
});
