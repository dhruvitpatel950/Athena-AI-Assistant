import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // In development, send API requests to the backend on port 8000.
  server: { proxy: { '/health': 'http://127.0.0.1:8000' } },
})
