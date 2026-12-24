// Browser E2E: inject synthetic landmark sets into the LIVE app and assert the scene reacts (no camera needed).
import { serve, launch } from "./lib.mjs";
import { resolve } from "node:path";
const DIR = resolve(import.meta.dirname, "../../vehicleiq/ui/ar_component"), PAYLOAD = process.argv[2] || "/tmp/e2e/payload.json", OUT = process.argv[3] || "/tmp/e2e";
const HAND = `(o) => {
  const {index=0,middle=0,ring=0,pinky=0,thumbToIndex=false,thumbToMiddle=false,at=[0.5,0.7]} = o||{};
  const lm = Array.from({length:21},()=>({x:0,y:0,z:0})); const set=(i,x,y)=>{lm[i].x=at[0]+x; lm[i].y=at[1]-y;};
  set(0,0,0); const cfg={index:[5,8,-0.035,index],middle:[9,12,0,middle],ring:[13,16,0.03,ring],pinky:[17,20,0.055,pinky]};
  for (const [,[mcp,tip,x,curl]] of Object.entries(cfg)) { const ty=0.19-0.105*curl; set(mcp,x,0.1); set(mcp+1,x,0.1+(ty-0.1)*0.4); set(mcp+2,x,0.1+(ty-0.1)*0.7); set(tip,x,ty); }
  set(1,-0.04,0.03); set(2,-0.055,0.05); set(3,-0.065,0.07); set(4,-0.085,0.09);
  if (thumbToIndex) set(4, lm[8].x-at[0], at[1]-lm[8].y+0.004); if (thumbToMiddle) set(4, lm[12].x-at[0], at[1]-lm[12].y+0.004);
  return lm; }`;
const { srv, url } = await serve(DIR, PAYLOAD); const b = await launch(); const p = await b.newPage(); const errs = [];
p.on("pageerror", (e) => errs.push(e.message)); p.on("console", (m) => m.type() === "error" && errs.push(m.text()));
await p.goto(url + "/index.html?standalone&nocam&adaptive=0", { waitUntil: "load" }); await p.waitForFunction("window.__vehicleiqReady === true", { timeout: 30000 });
await p.evaluate(`window.H = ${HAND}`);
const wait = (ms) => new Promise((r) => setTimeout(r, ms)), S = (e) => p.evaluate(e);
const R = {}, ok = (name, cond, info) => { R[name] = { pass: !!cond, info }; console.log((cond ? "PASS " : "FAIL ") + name + (info ? "  " + JSON.stringify(info) : "")); };

await wait(1500); ok("starts formed", (await S("__vehicleiq.S.explode.v")) < 0.05);
await S("__vehicleiq.injectHands([H({})])"); await wait(2500);
let st = await S("({ex:__vehicleiq.S.explode.v, pose:__vehicleiq.S.pose, usingHand:__vehicleiq.S.usingHand, scene:document.getElementById('scene').textContent})");
ok("open hand explodes the model", st.usingHand && st.pose === "open" && st.ex > 0.8, st);
await p.screenshot({ path: OUT + "/hand_open.png" });
await S("__vehicleiq.injectHands([H({index:1,middle:1,ring:1,pinky:1})])"); await wait(2500);
st = await S("({ex:__vehicleiq.S.explode.v, pose:__vehicleiq.S.pose, scene:document.getElementById('scene').textContent})");
ok("fist assembles it back", st.pose === "fist" && st.ex < 0.1 && st.scene === "FORMED", st);
await S("__vehicleiq.injectHands([H({index:0.5,middle:0.5,ring:0.5,pinky:0.5})])"); await wait(2000);
const mid = await S("__vehicleiq.S.explode.v"); ok("half-open hand gives partial explode (proportional)", mid > 0.2 && mid < 0.8, { ex: mid });
const m0 = await S("__vehicleiq.S.modelId"); await S("__vehicleiq.injectHands([H({ring:1,pinky:1})])"); await wait(2500);
const m1 = await S("__vehicleiq.S.modelId"); ok("peace sign jumps to the next model", m0 !== m1, { from: m0, to: m1 });
await S("__vehicleiq.injectHands([H({at:[0.3,0.7]}),H({at:[0.7,0.7]})])"); await wait(600); await S("__vehicleiq.injectHands([H({at:[0.2,0.7]}),H({at:[0.8,0.7]})])"); await wait(1500);
const z = await S("__vehicleiq.S.zoom"); ok("two hands apart zoom in", z > 1.3, { zoom: z });
await p.screenshot({ path: OUT + "/hands_zoom.png" });
await S("__vehicleiq.injectHands([H({ring:1,pinky:1,index:0.2,thumbToMiddle:true})])"); await wait(2000);
const d = await S("__vehicleiq.S.dissolveTarget"); ok("snap pose dissolves into particles", d === 1, { dissolveTarget: d }); await wait(1500); await p.screenshot({ path: OUT + "/hand_snap_dissolved.png" });
await S("__vehicleiq.injectHands([H({index:1,middle:1,ring:1,pinky:1})])"); await wait(1500); ok("fist re-forms after dissolve", (await S("__vehicleiq.S.dissolveTarget")) === 0);
await S("__vehicleiq.clearHands()"); await wait(800); ok("hand lost -> falls back to manual/mouse control", (await S("__vehicleiq.S.usingHand")) === false);
// point + pinch -> component selection (needs explode so parts are separated)
await S("__vehicleiq.setModel('generic_sedan')"); await S("__vehicleiq.injectHands([H({})])"); await wait(2200);
const tip = await S(`(() => { const S=__vehicleiq.S; const c = document.querySelectorAll('.lb'); return null; })()`);
await S("__vehicleiq.clearHands(); __vehicleiq.setExplode(1)"); await wait(1500);
await S("__vehicleiq.select('brake_disc')"); await wait(300);
const card = await S("({shown:getComputedStyle(document.getElementById('card')).display, name:document.getElementById('cname').textContent, warn:document.getElementById('cwarn').textContent})");
ok("selecting a part opens its card with the safety notice", card.shown === "block" && /brake disc/i.test(card.name) && /Professional inspection/.test(card.warn), card);
const ev = await S("({ev:__vehicleiq.S.events})"); ok("no page errors", errs.length === 0, errs.slice(0, 3));
await b.close(); srv.close();
const fails = Object.entries(R).filter(([, v]) => !v.pass).length; console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
