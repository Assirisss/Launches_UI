import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: './src/test-setup.js',
  },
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
        changeOrigin: true,
        secure: false,
        ws: true,
        configure: (proxy, _options) => {
          proxy.on('error', (err, _req, _res) => {
            console.log('proxy error', err);
          });
          proxy.on('proxyReq', (proxyReq, req, _res) => {
            console.log('Sending Request to the Target:', req.method, req.url);
          });
          proxy.on('proxyRes', (proxyRes, req, _res) => {
            console.log('Received Response from the Target:', proxyRes.statusCode, req.url);
          });
        }
      },
      '/books': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false
      },
      '/health': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false
      },
      '/webui': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        secure: false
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

