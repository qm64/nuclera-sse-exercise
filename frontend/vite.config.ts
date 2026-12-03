import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const BACKEND_URL = 'http://localhost:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // The browser calls relative /api paths; the dev server forwards them to the backend.
    proxy: { '/api': BACKEND_URL },
  },
})
