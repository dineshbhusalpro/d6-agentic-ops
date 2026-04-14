import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

/**
 * Vite configuration for d6-agent-ops frontend.
 * Proxies /api requests to the Express server in development.
 */
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.API_TARGET ?? "http://localhost:3001",
        changeOrigin: true,
      },
    },
  },
});
