import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

// Em desenvolvimento, /api é repassado para o backend Flask.
// Padrão: Flask local (127.0.0.1:5009). Para usar a API da VPS, crie .env.local com:
//   VITE_API_TARGET=https://clima.fazboafe.com.br
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const alvo = env.VITE_API_TARGET || "http://127.0.0.1:5009";
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: { "/api": { target: alvo, changeOrigin: true, secure: true } },
    },
  };
});
