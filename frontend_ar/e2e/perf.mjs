// Measures what can honestly be measured headlessly: bundle sizes and model build time. Rendering fps here is SOFTWARE GL (SwiftShader) and not representative of a GPU.
import { serve, launch } from "./lib.mjs";
import { resolve } from "node:path"; import { statSync, readdirSync } from "node:fs";
const DIR = resolve(import.meta.dirname, "../../vehicleiq/ui/ar_component"), PAYLOAD = process.argv[2] || "/tmp/e2e/payload.json";
const size = (f) => statSync(f).size / 1024, mp = readdirSync(DIR + "/mediapipe").reduce((a, f) => a + statSync(DIR + "/mediapipe/" + f).size, 0) / 1048576;
const { srv, url } = await serve(DIR, PAYLOAD); const b = await launch(); const p = await b.newPage();
await p.goto(url + "/index.html?standalone&nocam&adaptive=0&particles=60000", { waitUntil: "load" }); await p.waitForFunction("window.__vehicleiqReady === true", { timeout: 30000 });
const out = await p.evaluate(`(async () => { const ids = ['generic_sedan','generic_ev','generic_scooter','generic_adventure']; const r = {};
  for (const id of ids) { const t = performance.now(); __vehicleiq.setModel(id); r[id] = { build_ms: +(performance.now() - t).toFixed(0), particles: __vehicleiq.S.model.particles, labels: document.querySelectorAll('.lb').length }; await new Promise(r => setTimeout(r, 50)); }
  const t = performance.now(); __vehicleiq.setModel('generic_sedan'); r.cached_switch_ms = +(performance.now() - t).toFixed(1); return r; })()`);
await new Promise((r) => setTimeout(r, 2500)); const fps = await p.evaluate("+__vehicleiq.S.fps.toFixed(0)");
console.log(JSON.stringify({ ar_js_kb: +size(DIR + "/ar.js").toFixed(0), mediapipe_mb: +mp.toFixed(1), models: out, software_gl_fps_60k_particles: fps }, null, 1)); await b.close(); srv.close();
