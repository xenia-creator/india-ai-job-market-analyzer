import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The UI calls /api/...; Vite forwards it to FastAPI on :8000 (no CORS needed).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
