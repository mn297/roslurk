import { defineConfig } from 'vitest/config'
import type { ProxyOptions } from 'vite'

const backend = 'http://127.0.0.1:8767' // the default port of `roslurk serve`

/**
 * Give a proxied WebSocket the backend's own origin when the browser's origin is the dev server's own. `serve` accepts
 * a socket only from its own origin, and any other origin passes unchanged, so `serve` still refuses it.
 */
const ownOrigin: ProxyOptions = {
  target: backend,
  ws: true,
  changeOrigin: true,
  configure: (proxy) =>
    proxy.on('proxyReqWs', (proxyReq, req) => {
      if (req.headers.origin === `http://${req.headers.host}`) proxyReq.setHeader('origin', backend)
    }),
}

export default defineConfig({
  oxc: { jsx: { runtime: 'automatic' } }, // Vite 8 transforms with oxc and ignores the esbuild options
  // For `npm run dev`. `changeOrigin` sends the backend its own Host, which `serve` checks.
  server: { proxy: { '/api': { target: backend, changeOrigin: true }, '/ws': ownOrigin } },
  test: {
    include: ['src/**/*.test.ts', 'promo/**/*.test.ts'], // keeps vitest away from the Playwright files in e2e/ and promo/
    silent: false, // vitest hides the logs of passing tests by default; W14 prints its measurement
  },
})
