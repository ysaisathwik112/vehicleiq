// Bundles src/ + three.js into ../vehicleiq/ui/ar_component/ and copies the MediaPipe Hands runtime (offline, no CDN).
import { build } from "esbuild";
import { cpSync, mkdirSync, readFileSync, writeFileSync, existsSync, statSync } from "node:fs";
const OUT = "../vehicleiq/ui/ar_component";
mkdirSync(`${OUT}/mediapipe`, { recursive: true });
await build({ entryPoints: ["src/main.js"], bundle: true, minify: true, format: "iife", target: "es2020", outfile: `${OUT}/ar.js`, legalComments: "none" });
writeFileSync(`${OUT}/index.html`, readFileSync("index.template.html", "utf8"));
const MP = "node_modules/@mediapipe/hands";
if (!existsSync(MP)) throw new Error("run `npm install` first (needs @mediapipe/hands)");
for (const f of ["hands.js", "hands_solution_packed_assets_loader.js", "hands_solution_packed_assets.data", "hands_solution_simd_wasm_bin.js", "hands_solution_simd_wasm_bin.wasm",
  "hands_solution_wasm_bin.js", "hands_solution_wasm_bin.wasm", "hands.binarypb", "hand_landmark_lite.tflite", "hand_landmark_full.tflite"]) cpSync(`${MP}/${f}`, `${OUT}/mediapipe/${f}`);
if (existsSync(`${MP}/LICENSE`)) cpSync(`${MP}/LICENSE`, `${OUT}/mediapipe/LICENSE`);
console.log("built ar.js:", (statSync(`${OUT}/ar.js`).size / 1024).toFixed(0), "KB");
