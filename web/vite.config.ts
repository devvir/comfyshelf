import { configDefaults, defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

// Development (npm run dev): the page with hot reload; the API, the images and the thumbnails from ComfyShelf's
// server (API_URL). In Docker the page is built and served by nginx instead (Dockerfile).
const api = process.env.API_URL || 'http://127.0.0.1:8764';

export default defineConfig({
  plugins: [react()],
  server: {
    host: process.env.WEB_HOST || '127.0.0.1',
    port: Number(process.env.WEB_PORT || 8765),
    strictPort: true,
    // a tunnel's host name (ngrok) is let through like the machine's own; who gets in is the API's to decide (app/access.py)
    allowedHosts: ['.ngrok-free.app', '.ngrok-free.dev', '.ngrok.app', '.ngrok.dev', '.ngrok.io', ...(process.env.ALLOWED_HOSTS || '').split(',').filter(Boolean)],
    proxy: { '/api': api, '/file': api, '/thumb': api },
  },
  test: { environment: 'jsdom', exclude: [...configDefaults.exclude, 'e2e/**'] },
});
