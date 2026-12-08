import { createRequire } from "node:module"; import path from "node:path"; import fs from "node:fs";
const NPM = "/home/claude/work/v4/tools/build_standins/node_modules";
const esbuild = createRequire(NPM + "/")("esbuild"); const here = path.dirname(new URL(import.meta.url).pathname);
await esbuild.build({ entryPoints: [path.join(here, "gaze_entry.ts")], bundle: true, outfile: path.join(here, "dist/gaze.js"), format: "esm", target: "es2022", nodePaths: [NPM], logLevel: "warning", define: { "import.meta.env": JSON.stringify({ BASE_URL: "/" }) } });
fs.writeFileSync(path.join(here, "dist/gaze.html"), '<!doctype html><html><body style="margin:0;background:#16264a"><div id="c" style="width:200px;height:250px"></div><script type="module" src="/gaze.js"></script></body></html>');
console.log("gaze bundle ok");
