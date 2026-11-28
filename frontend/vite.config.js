import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vuetify from 'vite-plugin-vuetify'

// Vite = dev server (hot reload on :5173) + production bundler (`npm run build` -> dist/).
// vite-plugin-vuetify auto-imports only the Vuetify components we actually use (smaller bundle).
export default defineConfig(({ command }) => ({
  plugins: [vue(), vuetify({ autoImport: true })],
  server: { port: 5173, strictPort: true },
  // GitHub Pages serves this repo at https://<user>.github.io/SWGOH-Mods/, so production asset
  // URLs need that prefix. Must match the repo name exactly (case-sensitive). Dev stays at "/".
  base: command === 'build' ? '/SWGOH-Mods/' : '/',
}))
