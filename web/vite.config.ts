import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 5173,
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('recharts') || id.includes('d3-') || id.includes('victory-vendor')) {
            return 'recharts'
          }
          if (id.includes('framer-motion')) {
            return 'motion'
          }
          if (id.includes('@radix-ui')) {
            return 'radix'
          }
          if (id.includes('@tanstack') || id.includes('zustand')) {
            return 'state'
          }
          if (id.includes('node_modules/react/') || id.includes('node_modules/react-dom/') || id.includes('node_modules/scheduler/')) {
            return 'react'
          }
        },
      },
    },
    chunkSizeWarningLimit: 600,
  },
})
