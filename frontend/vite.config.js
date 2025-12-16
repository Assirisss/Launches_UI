import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    host: true, // Разрешаем доступ извне (для Docker)
    hmr: {
      // Hot Module Replacement для быстрого обновления
      overlay: true
    },
    watch: {
      // Отслеживание изменений файлов
      usePolling: false
    },
    // Включаем поддержку SPA (Single Page Application) маршрутизации
    // Все маршруты, которые не являются файлами, будут возвращать index.html
    fs: {
      strict: false
    },
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true
      },
      '/books': {
        target: 'http://localhost:8000',
        changeOrigin: true
      },
      '/health': {
        target: 'http://localhost:8000',
        changeOrigin: true
      },
      '/webui': {
        target: 'http://localhost:8000',
        changeOrigin: true
      },
      '/documents': {
        target: 'http://localhost:9621',
        changeOrigin: true
      },
      '/graphs': {
        target: 'http://localhost:9621',
        changeOrigin: true
      },
      '/graph/label': {
        target: 'http://localhost:9621',
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
  // В production статические файлы будут в /static/, но base должен быть '/'
  // потому что FastAPI отдает index.html из корня, а assets из /static/
  base: '/'
})

