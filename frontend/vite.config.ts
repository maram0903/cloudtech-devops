import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En développement, Vite joue le rôle de passerelle : /api/<service>/... → service local.
const services = ["auth", "admin", "employee", "project", "monitoring", "incident", "notification", "reporting"];
const proxy = Object.fromEntries(
  services.map((s, i) => [
    `/api/${s}`,
    {
      target: process.env[`VITE_${s.toUpperCase()}_URL`] ?? `http://localhost:${8001 + i}`,
      changeOrigin: true,
      rewrite: (p: string) => p.replace(new RegExp(`^/api/${s}`), ""),
    },
  ]),
);

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: { port: 5173, proxy },
  build: { outDir: "dist", sourcemap: false, chunkSizeWarningLimit: 900 },
});
