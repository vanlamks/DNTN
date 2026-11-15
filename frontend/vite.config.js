import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const proxy = {
  // Frontend gọi /api/... cùng origin; Vite chuyển tiếp về backend (nhờ vậy chỉ cần MỘT đường hầm ngrok, không dính CORS)
  '/api': { target: 'http://localhost:8000', changeOrigin: true },
}

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy, allowedHosts: true },    // allowedHosts: cho phép tên miền *.ngrok-free.app
  preview: { port: 4173, proxy, allowedHosts: true },   // npm run build && npm run preview: bản build, nhẹ và ổn định hơn dev
})
