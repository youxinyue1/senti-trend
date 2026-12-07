import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8081'
    }
  },
  preview: {
    port: 4173,
    proxy: {
      '/api': 'http://localhost:8081'
    }
  }
})
