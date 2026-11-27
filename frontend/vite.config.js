import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vuetify from 'vite-plugin-vuetify'

// Vite = dev server (hot reload on :5173) + production bundler (`npm run build` -> dist/).
// vite-plugin-vuetify auto-imports only the Vuetify components we actually use (smaller bundle).
export default defineConfig({
  plugins: [vue(), vuetify({ autoImport: true })],
  server: { port: 5173, strictPort: true },
  // Phase 5 will set `base: '/<repo-name>/'` for GitHub Pages.
})
