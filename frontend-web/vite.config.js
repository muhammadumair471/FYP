import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
export default {
  plugins: [react(), tailwind()],
  server: {
    proxy: {
      "/api/v1": {
        target: process.env.DISPATCH_API_TARGET || "http://127.0.0.1:8000",
        changeOrigin: false,
      },
    },
  },
};
