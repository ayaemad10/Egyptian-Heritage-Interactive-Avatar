import { createRequire } from "node:module";
const req = createRequire("/home/claude/work/v4/tools/build_standins/node_modules/");
const esbuild = req("esbuild");
await esbuild.build({ entryPoints: ["harness.js"], bundle: true, outfile: "dist/harness.js", format: "iife", nodePaths: ["/home/claude/work/v4/tools/build_standins/node_modules"], logLevel: "warning" });
import fs from "node:fs";
fs.writeFileSync("dist/index.html", '<!doctype html><html><body><script src="harness.js"></script></body></html>');
console.log("harness ok");
