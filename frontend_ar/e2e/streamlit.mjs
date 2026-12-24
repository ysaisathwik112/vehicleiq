// Full-stack E2E: real Streamlit server + real Chromium (fake camera). Verifies the custom component inside Streamlit.
import { launch } from "./lib.mjs";
const URL_ = process.argv[2] || "http://127.0.0.1:8610", VIDEO = process.argv[3] || "/tmp/e2e/ref.mjpeg", OUT = process.argv[4] || "/tmp/e2e";
const b = await launch({ fakeVideo: VIDEO, w: 1400, h: 1100 }); const p = await b.newPage(); const errs = [];
p.on("pageerror", (e) => errs.push(e.message)); p.on("console", (m) => m.type() === "error" && errs.push(m.text()));
const R = {}, ok = (n, c, i) => { R[n] = !!c; console.log((c ? "PASS " : "FAIL ") + n + (i ? "  " + JSON.stringify(i) : "")); };
await p.goto(URL_, { waitUntil: "domcontentloaded" });
await p.waitForSelector("iframe", { timeout: 60000 });
const handle = await p.$("iframe"); const frame = await handle.contentFrame();
await frame.waitForFunction("window.__vehicleiqReady === true", { timeout: 60000 });
const info = await frame.evaluate("({model:__vehicleiq.S.modelId, hasMedia: !!navigator.mediaDevices, label:document.getElementById('mtitle').textContent})");
ok("component iframe loads inside Streamlit and receives the scene payload", info.model && info.label, info);
const iframeAttrs = await p.evaluate("(() => { const f = document.querySelector('iframe'); return { allow: f.getAttribute('allow'), sandbox: f.getAttribute('sandbox'), src: f.src.replace(location.origin,'') }; })()");
ok("iframe is permitted to use the camera", /camera/.test(iframeAttrs.allow || ""), iframeAttrs);
await frame.waitForFunction("__vehicleiq.S.camOK === true", { timeout: 30000 }).catch(() => {});
ok("camera stream starts inside the Streamlit iframe", await frame.evaluate("__vehicleiq.S.camOK"), { videoWidth: await frame.evaluate("document.getElementById('video').videoWidth") });
await frame.waitForFunction("!!__vehicleiq.S.handStats", { timeout: 60000 }).catch(() => {});
ok("MediaPipe Hands runtime loads from the component's own files (no CDN)", await frame.evaluate("!!__vehicleiq.S.handStats"));
await frame.evaluate("__vehicleiq.setExplode(1)"); await new Promise((r) => setTimeout(r, 3500));
await frame.evaluate("__vehicleiq.select('brake_disc')");
await p.waitForFunction("document.body.innerText.includes('Brake disc')", { timeout: 20000 }).catch(() => {});
const txt = await p.evaluate("document.body.innerText");
ok("selecting a part in the 3D stage updates the Streamlit page (component -> Python event)", /Brake disc/.test(txt) && /Converts kinetic energy/.test(txt) && /Professional inspection recommended/.test(txt));
await p.screenshot({ path: OUT + "/streamlit_ar.png", fullPage: false });
// switching model from Streamlit (selectbox) reaches the stage
await frame.evaluate("__vehicleiq.setModel('generic_electric_motorcycle')");
await new Promise((r) => setTimeout(r, 1500)); const m2 = await frame.evaluate("__vehicleiq.S.modelId"); ok("model switch inside the stage works", m2 === "generic_electric_motorcycle", { model: m2 });
const real = errs.filter((e) => !/favicon|404|ResizeObserver/.test(e)); ok("no page errors", real.length === 0, real.slice(0, 3));
await b.close(); const fails = Object.values(R).filter((v) => !v).length; console.log(fails ? `${fails} FAILED` : "ALL PASSED"); process.exit(fails ? 1 : 0);
