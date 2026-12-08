import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5173, strictPort: true },
  // Avatars and the viseme model are served from /public, so nothing is fetched from a CDN at runtime
  // (except the optional Google Fonts stylesheet in index.html, which has local fallbacks).
  assetsInclude: ["**/*.glb", "**/*.bin"],
});
