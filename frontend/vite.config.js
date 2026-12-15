import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'MNEMIA',
        short_name: 'MNEMIA',
        description: 'Archiver, rechercher et explorer les mÃ©moires du dÃ©partement.',
        lang: 'fr',
        start_url: '/',
        display: 'standalone',
        theme_color: '#24423B',
        background_color: '#F8FAF9',
        icons: [
          { src: '/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: '/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
  test: { environment: 'jsdom', globals: true, setupFiles: './src/setupTests.js', css: false },
      },
    }),
  ],
  test: { environment: 'jsdom', globals: true, setupFiles: './src/setupTests.js', css: false },
})

