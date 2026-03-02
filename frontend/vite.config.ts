import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // Auth routes → Node.js auth server (port 3000)
      '/login': { target: 'http://localhost:3000', changeOrigin: true },
      '/logout': { target: 'http://localhost:3000', changeOrigin: true },
      '/api/me': { target: 'http://localhost:3000', changeOrigin: true },
      '/api/secure-health-data': { target: 'http://localhost:3000', changeOrigin: true },

      // Alerts routes → Node.js alerts service (port 8001)
      '/api/v1/alerts': { target: 'http://localhost:8001', changeOrigin: true },

      // All other /api routes → Python FastAPI backend (port 8000)
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          react: ['react', 'react-dom', 'react-router-dom'],
          query: ['@tanstack/react-query'],
          motion: ['framer-motion'],
          chart: ['recharts'],
          graph: ['cytoscape'],
        },
      },
    },
  },
})
