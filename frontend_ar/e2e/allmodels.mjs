// Renders every model in the real AR stage (formed + exploded) for visual comparison.
import { serve, launch } from "./lib.mjs";
import { resolve } from "node:path";
const DIR = resolve(import.meta.dirname, "../../vehicleiq/ui/ar_component"), PAYLOAD = process.argv[2] || "/tmp/e2e/payload.json", OUT = process.argv[3] || "/tmp/e2e/all";
const { srv, url } = await serve(DIR, PAYLOAD); const b = await launch({ w: 1100, h: 640 }); const p = await b.newPage(); const errs = [];
p.on("pageerror", (e) => errs.push(e.message));
await p.goto(url + "/index.html?standalone&nocam&adaptive=0&particles=45000", { waitUntil: "load" }); await p.waitForFunction("window.__vehicleiqReady === true", { timeout: 30000 });
const ids = await p.evaluate("__vehicleiq.S.payload.models.map(m => m.id)");
await p.evaluate("document.getElementById('panel').style.display='none';document.getElementById('nav').style.display='none';document.getElementById('tele').style.display='none';document.getElementById('tools').style.display='none';document.getElementById('title').style.display='none'");
for (const id of ids) {
  await p.evaluate(`__vehicleiq.setModel('${id}'); __vehicleiq.setExplode(0); __vehicleiq.S.autoYaw = 0.55; __vehicleiq.S.zoom = 1.0;`); await new Promise((r) => setTimeout(r, 1800));
  await p.screenshot({ path: `${OUT}/${id}_formed.png`, clip: { x: 100, y: 60, width: 900, height: 520 } });
}
console.log("shots:", ids.length, "errors:", JSON.stringify(errs)); await b.close(); srv.close();
