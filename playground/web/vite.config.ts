import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: '/',
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  // Dev proxy: forward /api calls to the FastAPI server so `pnpm dev` works
  // without CORS issues. Production: Vite dist is served by FastAPI directly.
  server: {
    proxy: {
      '/api': 'http://localhost:7860',
    },
  },
  build: {
    outDir: 'dist',
  },
})
