import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8225',
      '/login': 'http://127.0.0.1:8225',
      '/logout': 'http://127.0.0.1:8225',
      '/state': 'http://127.0.0.1:8225',
      '/save': 'http://127.0.0.1:8225',
      '/app': 'http://127.0.0.1:8225'
    }
  }
})
