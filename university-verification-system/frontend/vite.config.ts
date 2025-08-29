import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/recognition': 'http://localhost:8000',
      '/students': 'http://localhost:8000',
      '/violence': 'http://localhost:8000',
      '/admin': 'http://localhost:8000',
      '/stats': 'http://localhost:8000',
      '/media': 'http://localhost:8000',
      '/docs': 'http://localhost:8000',
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true
      }
    }
  }
})
