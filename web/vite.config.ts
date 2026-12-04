import { configDefaults, defineConfig } from 'vitest/config';
import type { Plugin } from 'vite';
import react from '@vitejs/plugin-react';

// The page and its code come from here (with hot reload); the API, the images and the thumbnails from
// ComfyShelf's server (API_URL).
const api = process.env.API_URL || 'http://127.0.0.1:8764';

// In Docker (RESTART_ON_DEPS): when package-lock.json changes (a git pull that adds a package), stop, so the
// container starts again and installs it before serving (docker-compose.yml: npm install, then this).
const restartOnDeps = (): Plugin => ({
  name: 'restart-on-deps',
  configureServer(server) {
    if (!process.env.RESTART_ON_DEPS) return;
    server.watcher.add('package-lock.json');
    server.watcher.on('change', f => {
      if (f.endsWith('package-lock.json')) { server.config.logger.info('packages changed: restarting to install them'); process.exit(0); }
    });
  },
});

export default defineConfig({
  plugins: [react(), restartOnDeps()],
  server: {
    host: process.env.WEB_HOST || '127.0.0.1',
    port: Number(process.env.WEB_PORT || 8765),
    strictPort: true,
    proxy: { '/api': api, '/file': api, '/thumb': api },
  },
  test: { environment: 'jsdom', exclude: [...configDefaults.exclude, 'e2e/**'] },
});
