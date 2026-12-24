import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Configuration des tests (séparée de vite.config.ts pour ne pas toucher à la configuration de build/PWA).
export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    testTimeout: 20000,
    setupFiles: ["./src/test/setup.ts", "./src/test/ecran-mobile.ts"],
    include: ["src/**/*.test.{ts,tsx,jsx}"],
    restoreMocks: true,
    unstubEnvs: true,
    unstubGlobals: true,
  },
});
