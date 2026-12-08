// Bundles the real frontend source for the browser test with esbuild; only renderer.ts is swapped for the mock.
import { createRequire } from "node:module";
import path from "node:path";
const NPM = process.env.NPM_TOOLS ?? "/opt/npm-tools/node_modules";
const esbuild = createRequire(NPM + "/")("esbuild");
const here = path.dirname(new URL(import.meta.url).pathname);
await esbuild.build({
  entryPoints: [path.join(here, "entry.tsx")], bundle: true, outdir: path.join(here, "dist"), format: "iife", target: "es2022",
  jsx: "automatic", nodePaths: [NPM], sourcemap: false, logLevel: "warning",
  define: { "import.meta.env": JSON.stringify({ BASE_URL: "/", VITE_ZAKERA_URL: "http://127.0.0.1:8000", VITE_TTS_URL: "http://127.0.0.1:8001", VITE_MAX_SPEECH_CHARS: "700" }) },
  plugins: [{ name: "mock-renderer", setup(b) {
    b.onResolve({ filter: /\/renderer$/ }, (a) => (a.importer.includes("vendor/talking-avatar") ? { path: path.join(here, "mock_renderer.ts") } : null));
  } }],
});
console.log("bundle ok");
