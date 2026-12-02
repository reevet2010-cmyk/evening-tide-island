import { defineConfig } from 'vite'

export default defineConfig({
  base: './',
  build: {
    rollupOptions: {
      input: { island:'index.html', autumn:'autumn.html' },
      output: {
        manualChunks(id) {
          if (id.includes('/three/build/three.core.js')) return 'three-core'
          if (id.includes('/three/')) return 'three-renderer'
        },
      },
    },
  },
})
