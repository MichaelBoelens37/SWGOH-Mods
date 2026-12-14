import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import vuetify from 'vite-plugin-vuetify'

/**
 * Content-Security-Policy for production builds (GitHub Pages can't send headers, so it's a <meta> tag).
 * Deny by default: only our own scripts, styles, fonts and images, and network calls only to our API.
 * 'unsafe-inline' is limited to STYLES because Vuetify injects its theme as an inline <style>; scripts
 * stay strict, which is what blocks injected-script attacks. Not added in dev: it would block Vite's
 * live-reload connection.
 */
function contentSecurityPolicy(apiUrl) {
  const api = new URL(apiUrl)
  const directives = [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    "font-src 'self' data:",
    `connect-src 'self' ${api.origin}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'none'",
  ]
  if (api.protocol === 'https:') directives.push('upgrade-insecure-requests')
  return {
    name: 'content-security-policy',
    apply: 'build',
    transformIndexHtml: () => [
      { tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content: directives.join('; ') }, injectTo: 'head-prepend' },
    ],
  }
}

// Vite = dev server (hot reload on :5173) + production bundler (`npm run build` -> dist/).
// vite-plugin-vuetify auto-imports only the Vuetify components we actually use (smaller bundle).
export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  return {
    plugins: [vue(), vuetify({ autoImport: true }), contentSecurityPolicy(env.VITE_API_URL || 'http://localhost:8000')],
    server: { port: 5173, strictPort: true },
    // GitHub Pages serves this repo at https://<user>.github.io/SWGOH-Mods/, so production asset
    // URLs need that prefix. Must match the repo name exactly (case-sensitive). Dev stays at "/".
    base: command === 'build' ? '/SWGOH-Mods/' : '/',
  }
})
