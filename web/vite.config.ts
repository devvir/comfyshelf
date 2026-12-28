import { configDefaults, defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

// Development (npm run dev): the page with hot reload; the API, the images and the thumbnails from ComfyShelf's
// server (API_URL). In Docker the page is built and served by nginx instead (Dockerfile).
const target = process.env.API_URL || 'http://127.0.0.1:8764';
// as nginx does in Docker: the API learns the address the page was opened at (whether a change comes from this page:
// app/access.py's from_elsewhere) and the device a request came from (who may reach it)
const api = {
  target,
  configure: (proxy: { on: (ev: 'proxyReq', f: (p: { setHeader: (k: string, v: string) => void }, req: { headers: Record<string, string | string[] | undefined>; socket: { remoteAddress?: string } }) => void) => void }) =>
    proxy.on('proxyReq', (p, req) => {
      if (req.headers.host) p.setHeader('x-forwarded-host', String(req.headers.host));
      p.setHeader('x-real-ip', (req.socket.remoteAddress || '127.0.0.1').replace(/^::ffff:/, ''));
    }),
};

export default defineConfig({
  plugins: [react()],
  cacheDir: process.env.VITE_CACHE || undefined,  // the browser tests run side by side: each run prepares its own (tools/e2e)
  server: {
    host: process.env.WEB_HOST || '127.0.0.1',
    port: Number(process.env.WEB_PORT || 8765),
    strictPort: true,
    // a tunnel's host name (ngrok, Tailscale) is let through like the machine's own; who gets in is the API's to decide (app/access.py)
    allowedHosts: ['.ngrok-free.app', '.ngrok-free.dev', '.ngrok.app', '.ngrok.dev', '.ngrok.io', '.ts.net', ...(process.env.ALLOWED_HOSTS || '').split(',').filter(Boolean)],
    proxy: { '/api': api, '/file': api, '/thumb': api, '/preview': api, '/frame': api },
    fs: { allow: ['.', '../docs', '../extensions'] },  // Help's pages are beside the page's folder, and so are the extensions (their unit tests)
  },
  // the built page, served as nginx serves it in Docker (PW_BUNDLE=1 npx playwright test: the browser tests on what ships)
  // also how WEB_BUILT=1 ./shelf dev serves the page (docker/dev-start.sh): there the host and the port are given to it
  preview: { host: '127.0.0.1', strictPort: true, allowedHosts: ['.ngrok-free.app', '.ngrok-free.dev', '.ngrok.app', '.ngrok.dev', '.ngrok.io', '.ts.net', ...(process.env.ALLOWED_HOSTS || '').split(',').filter(Boolean)], proxy: { '/api': api, '/file': api, '/thumb': api, '/preview': api, '/frame': api } },
  test: { environment: 'jsdom', include: [...configDefaults.include, '../extensions/*/tests/**/*.test.ts'], exclude: [...configDefaults.exclude, 'e2e/**', 'shots/**'] },
});
