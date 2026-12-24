import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa";
import { scopeCss } from "./scopeCss.ts";

export default defineConfig(({ mode }) => ({
  // `vite --mode demo` (npm run dev:demo) : mode démonstration sans backend, sauvegardes comprises (voir src/api/demo.ts).
  define: mode === "demo"
    ? { "import.meta.env.VITE_DEMO_MODE": '"true"', "import.meta.env.VITE_API_ACTIVE": '"backups"' }
    : {},
  css: { postcss: { plugins: [scopeCss] } },
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["favicon.svg", "icon-192.png", "icon-512.png"],
      manifest: {
        name: "MNEMIA — Archives des mémoires · ENSPD",
        short_name: "MNEMIA",
        description: "Archiver, rechercher et explorer les mémoires du département.",
        lang: "fr",
        start_url: "/",
        display: "standalone",
        background_color: "#f8faf9",
        theme_color: "#24423b",
        icons: [
          { src: "icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "icon-512.png", sizes: "512x512", type: "image/png" },
          { src: "icon-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
        ],
      },
      workbox: {
        navigateFallback: "/index.html",
        navigateFallbackDenylist: [/^\/api\//],
        // Les appels API ne sont jamais mis en cache
        runtimeCaching: [],
      },
    }),
  ],
  server: {
    port: 5173,
    proxy: { "/api": { target: process.env.VITE_API_TARGET ?? "http://localhost:8000", changeOrigin: true } },
  },
}));
