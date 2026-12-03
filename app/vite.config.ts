import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Relative base: the same build runs inside Tauri, from any static web server, or a sub-folder.
export default defineConfig({
  base: "./",
  plugins: [react()],
  clearScreen: false,
  server: { port: 5174, strictPort: true },
  worker: { format: "es" },
  build: { target: "es2022", chunkSizeWarningLimit: 6000 },
  test: { environment: "node" },
});
