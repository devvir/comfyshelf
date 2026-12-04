import { configDefaults, defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

// The page and its code come from here (with hot reload); the API, the images and the thumbnails from
// ComfyShelf's server (API_URL).
const api = process.env.API_URL || 'http://127.0.0.1:8764';

export default defineConfig({
  plugins: [react()],
  server: {
    host: process.env.WEB_HOST || '127.0.0.1',
    port: Number(process.env.WEB_PORT || 8765),
    strictPort: true,
    proxy: { '/api': api, '/file': api, '/thumb': api },
  },
  test: { environment: 'jsdom', exclude: [...configDefaults.exclude, 'e2e/**'] },
});
