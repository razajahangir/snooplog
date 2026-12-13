import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // The API is same-origin in dev, so the session cookie and the Google callback just work.
  server: { proxy: { '/api': process.env.API_URL ?? 'http://localhost:8000' } },
  // The plan editor loads lazily. Pre-bundling its packages stops the dev server from
  // discovering them mid-session, re-optimizing, and failing the first import.
  optimizeDeps: {
    include: [
      '@codemirror/state',
      '@codemirror/view',
      '@codemirror/commands',
      '@codemirror/language',
      '@codemirror/lang-markdown',
      '@lezer/markdown',
      '@lezer/highlight',
    ],
  },
})
