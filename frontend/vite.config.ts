import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development the API runs on Django; /api is proxied so the browser never
// makes cross-origin calls. Port 8000 is used by another project on this machine,
// so the API runs on 8100. Override with VITE_API_PROXY if you need a different port.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': process.env.VITE_API_PROXY ?? 'http://127.0.0.1:8100',
    },
  },
})
