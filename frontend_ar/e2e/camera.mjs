// Browser E2E with a REAL camera stream (fake capture device fed from a video file) and the real MediaPipe Hands model.
import { serve, launch } from "./lib.mjs";
import { resolve } from "node:path";
const DIR = resolve(import.meta.dirname, "../../vehicleiq/ui/ar_component"), PAYLOAD = process.argv[2] || "/tmp/e2e/payload.json", VIDEO = process.argv[3] || "/tmp/e2e/ref.mjpeg", OUT = process.argv[4] || "/tmp/e2e", SECS = +(process.argv[5] || 24);
const { srv, url } = await serve(DIR, PAYLOAD); const b = await launch({ fakeVideo: VIDEO, w: 1280, h: 720 }); const p = await b.newPage(); const errs = [];
p.on("pageerror", (e) => errs.push(e.message)); p.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
await p.goto(url + "/index.html?standalone", { waitUntil: "load" }); await p.waitForFunction("window.__vehicleiqReady === true", { timeout: 30000 });
const wait = (ms) => new Promise((r) => setTimeout(r, ms)), S = (e) => p.evaluate(e);
await p.waitForFunction("__vehicleiq.S.camOK === true", { timeout: 20000 }).catch(() => {});
const t0 = Date.now(), samples = [], shots = [];
while ((Date.now() - t0) / 1000 < SECS) {
  const s = await S("({t:performance.now(), cam:__vehicleiq.S.camOK, hs: !!__vehicleiq.S.handStats, frames:__vehicleiq.S.handStats?.frames||0, detected:__vehicleiq.S.handStats?.detected||0, ms:__vehicleiq.S.handStats?.ms||0, n:(performance.now()-__vehicleiq.S.handsT<350)?__vehicleiq.S.hands.length:0, pose:__vehicleiq.S.pose, op:+__vehicleiq.S.openness.toFixed(2), ex:+__vehicleiq.S.explode.v.toFixed(2), model:__vehicleiq.S.modelId, vw:document.getElementById('video').videoWidth})");
  samples.push(s); const el = (Date.now() - t0) / 1000;
  if ([6, 12, 18].some((k) => el > k && !shots.includes(k))) { const k = [6, 12, 18].find((k) => el > k && !shots.includes(k)); shots.push(k); await p.screenshot({ path: `${OUT}/camera_${k}s.png` }); }
  await wait(400);
}
const last = samples.at(-1), withHand = samples.filter((s) => s.n > 0).length, poses = {}; samples.forEach((s) => s.n > 0 && (poses[s.pose] = (poses[s.pose] || 0) + 1));
const report = { cameraStarted: last.cam, videoWidth: last.vw, handsRuntimeStarted: last.hs, framesProcessed: last.frames, framesWithHands: last.detected, samples: samples.length, samplesWithHandOnScreen: withHand, poseHistogram: poses,
  maxOpenness: Math.max(...samples.map((s) => s.op)), maxExplode: Math.max(...samples.map((s) => s.ex)), meanHandsMs: +(samples.reduce((a, s) => a + s.ms, 0) / samples.length).toFixed(1), modelsSeen: [...new Set(samples.map((s) => s.model))], pageErrors: errs.slice(0, 4) };
console.log(JSON.stringify(report, null, 1)); await b.close(); srv.close();
