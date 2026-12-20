import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8226',
      '/login': 'http://127.0.0.1:8226',
      '/logout': 'http://127.0.0.1:8226',
      '/state': 'http://127.0.0.1:8226',
      '/save': 'http://127.0.0.1:8226',
      '/app': 'http://127.0.0.1:8226'
    }
  }
})
