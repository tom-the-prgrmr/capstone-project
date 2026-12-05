import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  return {
    plugins: [react(), tailwindcss()],
    server: {
      // khi `npm run dev`, /api được chuyển tiếp sang FastAPI nên không cần CORS
      proxy: { '/api': env.VITE_DEV_API_TARGET || 'http://127.0.0.1:8000' },
    },
  }
})
