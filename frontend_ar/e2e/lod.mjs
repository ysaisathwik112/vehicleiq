import { serve, launch } from "./lib.mjs";
const { srv, url } = await serve(new URL("../../vehicleiq/ui/ar_component", import.meta.url).pathname, process.argv[2] || "/tmp/e2e/payload.json");
const b = await launch(); const p = await b.newPage();
await p.goto(url + "/index.html?standalone&nocam&particles=90000", { waitUntil: "load" }); await p.waitForFunction("window.__vehicleiqReady === true", { timeout: 30000 });
const s0 = await p.evaluate("({q:__vehicleiq.S.q, fps:+__vehicleiq.S.fps.toFixed(0)})"); await new Promise((r) => setTimeout(r, 14000));
const s1 = await p.evaluate("({q:+__vehicleiq.S.q.toFixed(2), fps:+__vehicleiq.S.fps.toFixed(0), tele:document.getElementById('t1').textContent})");
console.log(JSON.stringify({ start: s0, after14s: s1 })); await b.close(); srv.close();
