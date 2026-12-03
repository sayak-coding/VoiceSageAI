import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Development: `npm run dev` serves on :5173 and forwards /api to the Python API on :8000.
// Production: `npm run build` writes dashboard/dist, which the API serves at "/".
export default defineConfig({
  plugins: [react()],
  build: { chunkSizeWarningLimit: 600, rollupOptions: { output: { manualChunks: { react: ["react", "react-dom"], charts: ["recharts"] } } } },
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
