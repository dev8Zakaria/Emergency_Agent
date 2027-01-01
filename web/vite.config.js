import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const api = 'http://localhost'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: Object.fromEntries(['/chat', '/contenu', '/sessions', '/health', '/audio'].map((p) => [p, api])),
  },
})
