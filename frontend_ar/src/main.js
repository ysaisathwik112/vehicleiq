import * as THREE from "three";
import { buildModel, poseModel, setLOD, EXPLODE_GAIN } from "./scene.js";
import { startHands } from "./hands.js";
import { classify, roll, palmCenter, Gate, ZoomTracker, Ease, SENSITIVITY, LM, clamp, smoothstep } from "./gestures.js";
import { placeLabels } from "./layout.js";

const $ = (id) => document.getElementById(id);
const Q = new URLSearchParams(location.search);
const CONN = [[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],[13,17],[17,18],[18,19],[19,20],[0,17]];
const EMOJI = { open: "✋ Open", fist: "✊ Fist", peace: "✌ Peace", point: "☝ Point", pinch: "🤏 Pinch", snap: "🫰 Snap", moving: "✋ Moving" };

// ---------- Streamlit component protocol (no framework needed) ----------
const inStreamlit = window.parent !== window && !Q.has("standalone");
const post = (type, data = {}) => window.parent.postMessage({ isStreamlitMessage: true, type, ...data }, "*");
const emit = (value) => inStreamlit && post("streamlit:setComponentValue", { value, dataType: "json" });

// ---------- state ----------
const S = {
  payload: null, models: new Map(), model: null, modelId: null, token: 0,
  explode: new Ease(0, 0.14), dissolve: new Ease(0, 0.08), yaw: new Ease(0, 0.2), tilt: new Ease(0.25, 0.15), scale: new Ease(1, 0.15), pos: new THREE.Vector3(),
  manualExplode: 0, usingHand: false, handActive: false, zoom: 1, hands: [], handsT: 0, pose: "none", openness: 0, sens: "standard", yawBias: 0, autoYaw: 0.5, dissolveTarget: 0,
  hover: null, selected: null,
  tools: { particles: true, lines: true, labels: true, skeleton: true, mirror: true, video: true, help: true },
  raw: 0.016, q: 1, lowT: 0, hiT: 0, adaptive: !Q.has("adaptive") || Q.get("adaptive") !== "0", px: [], fps: 0, camFps: 0, handStats: null, last: performance.now(), titleT: 0, camOK: false, handsOK: false, events: { peace: 0, snap: 0 },
};
const peaceGate = new Gate(0.35, 1.5), snapGate = new Gate(0.25, 1.5), zoomT = new ZoomTracker();   // hold time / cooldown in seconds
const stage = $("stage"), video = $("video"), glc = $("gl"), handc = $("hand"), lines = $("lines"), labelsEl = $("labels");
const renderer = new THREE.WebGLRenderer({ canvas: glc, alpha: true, antialias: true, powerPreference: "high-performance" });
renderer.setClearColor(0x000000, 0);
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(50, 1.6, 0.1, 100); camera.position.set(0, 0, 8);
const modelRoot = new THREE.Group(); scene.add(modelRoot);
const hctx = handc.getContext("2d");
let W = 800, H = 600;

function toast(msg, ms = 6000) { const t = $("toast"); t.textContent = msg; t.style.display = "block"; clearTimeout(toast.h); toast.h = setTimeout(() => (t.style.display = "none"), ms); }
function resize() {
  W = stage.clientWidth; H = stage.clientHeight; const pr = Math.min(window.devicePixelRatio || 1, 2);
  renderer.setPixelRatio(pr); renderer.setSize(W, H, false); handc.width = W * pr; handc.height = H * pr; hctx.setTransform(pr, 0, 0, pr, 0, 0);
  camera.aspect = W / H; camera.updateProjectionMatrix(); lines.setAttribute("viewBox", `0 0 ${W} ${H}`);
  for (const m of S.models.values()) m.entries.forEach((e) => (e.points.material.uniforms.uPx.value = pr));
}
new ResizeObserver(resize).observe(stage);

// ---------- coordinate helpers ----------
function videoToStage(nx, ny) {
  const vw = video.videoWidth || 16, vh = video.videoHeight || 9, s = Math.max(W / vw, H / vh), ox = (W - vw * s) / 2, oy = (H - vh * s) / 2;
  return { x: ox + (S.tools.mirror ? 1 - nx : nx) * vw * s, y: oy + ny * vh * s };
}
function ndcToWorld(px, py, z = 0) {
  const v = new THREE.Vector3((px / W) * 2 - 1, -(py / H) * 2 + 1, 0.5).unproject(camera), d = v.sub(camera.position).normalize();
  return camera.position.clone().addScaledVector(d, (z - camera.position.z) / d.z);
}
const toPx = (v) => { const p = v.clone().project(camera); return { x: ((p.x + 1) / 2) * W, y: ((1 - p.y) / 2) * H }; };

// ---------- models ----------
function budget() { const q = +Q.get("particles"); return q > 0 ? q : (S.payload.settings?.particles ?? (innerWidth < 760 ? 25000 : 60000)); }
function getModel(id) {
  if (!S.models.has(id)) S.models.set(id, buildModel(S.payload.models.find((m) => m.id === id), budget(), renderer.getPixelRatio()));
  return S.models.get(id);
}
function setModel(id, silent = false) {
  const spec = S.payload.models.find((m) => m.id === id); if (!spec) return;
  if (S.model) modelRoot.remove(S.model.root);
  S.modelId = id; S.model = getModel(id); modelRoot.add(S.model.root); S.model.root.position.copy(S.model.center).negate(); setLOD(S.model, S.q);
  S.selected = null; S.hover = null; $("card").style.display = "none"; buildLabels();
  $("mtitle").textContent = spec.label; $("msub").textContent = spec.subtitle; $("gtag").textContent = (S.payload.groups.find((g) => g.id === spec.group)?.label ?? "VEHICLES");
  $("ttl").textContent = spec.label; $("tsub").textContent = spec.subtitle; S.titleT = 3.0;
  document.querySelectorAll("#groups button").forEach((b) => b.classList.toggle("on", b.dataset.id === spec.group));
  renderChips(spec.group);
  if (!silent) emit({ model: id, selected: null });
}
function renderChips(groupId) {
  const el = $("chips"); el.innerHTML = "";
  for (const m of S.payload.models.filter((x) => x.group === groupId)) {
    const b = document.createElement("button"); b.dataset.id = m.id; b.className = m.id === S.modelId ? "on" : "";
    const dot = document.createElement("i"); dot.style.background = m.dot; b.appendChild(dot); b.appendChild(document.createTextNode(m.label)); b.onclick = () => setModel(m.id); el.appendChild(b);
  }
}
function renderGroups() {
  const el = $("groups"); el.innerHTML = "";
  for (const g of S.payload.groups) {
    const n = S.payload.models.filter((m) => m.group === g.id).length, b = document.createElement("button"); b.dataset.id = g.id; b.textContent = `${g.label} · ${n}`;
    b.onclick = () => setModel(S.payload.models.find((m) => m.group === g.id).id); el.appendChild(b);
  }
}
function nextModel() { const ids = S.payload.models.map((m) => m.id); setModel(ids[(ids.indexOf(S.modelId) + 1) % ids.length]); toast("✌ Next model: " + S.payload.models.find((m) => m.id === S.modelId).label, 2200); }

// ---------- labels ----------
let labelNodes = [];
function buildLabels() {
  labelsEl.innerHTML = ""; lines.innerHTML = ""; labelNodes = [];
  for (const c of S.model.components) {
    const el = document.createElement("div"); el.className = "lb"; el.innerHTML = "<b></b><span></span>"; el.firstChild.textContent = c.name; el.lastChild.textContent = c.fn || ""; labelsEl.appendChild(el);
    const ln = document.createElementNS("http://www.w3.org/2000/svg", "polyline"); ln.setAttribute("fill", "none"); ln.setAttribute("stroke-width", "1"); lines.appendChild(ln);
    const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle"); dot.setAttribute("r", "2.5"); dot.setAttribute("fill", "#fff"); lines.appendChild(dot);
    labelNodes.push({ c, el, ln, dot, w: 0, ents: S.model.entries.filter((e) => e.part.id === c.id) });   // resolved once, not per frame
  }
}
const _v = new THREE.Vector3(), _t = new THREE.Vector3();
function componentPixel(n) {
  _v.set(0, 0, 0); for (const e of n.ents) _v.add(e.group.getWorldPosition(_t));
  return toPx(_v.multiplyScalar(1 / n.ents.length));
}
function pixels() { return labelNodes.map((n) => ({ n, p: componentPixel(n) })); }   // call once per frame (after matrices are updated)
function updateLabels(px, ex, diss) {
  const vis = S.tools.labels ? smoothstep(0.22, 0.5, ex) * (1 - diss) : 0, panelR = $("panel").offsetWidth + 26, narrow = W < 760;
  const cx = px.reduce((a, b) => a + b.p.x, 0) / (px.length || 1), top = 96, bottom = H - 70, gap = narrow ? 24 : 30;
  const sortedX = px.map((o) => o.p.x).sort((a, b) => a - b), med = sortedX[Math.floor(sortedX.length / 2)] ?? cx;   // median split -> balanced columns
  const L = px.filter((o) => o.p.x < med), R = px.filter((o) => o.p.x >= med);
  const yl = placeLabels(L.map((o) => ({ id: o.n.c.id, y: o.p.y - 12 })), top, bottom, gap), yr = placeLabels(R.map((o) => ({ id: o.n.c.id, y: o.p.y - 12 })), top, bottom, gap);
  for (const o of px) {
    const left = L.includes(o), n = o.n, sel = n.c.id === S.selected || n.c.id === S.hover;
    if (!n.w) n.w = n.el.offsetWidth || 120;
    const y = (left ? yl : yr)[n.c.id], x = left ? panelR : W - 16 - n.w, ax = left ? x + n.w + 6 : x - 6;
    n.el.style.cssText = `left:${x}px;top:${y}px;opacity:${vis};text-align:${left ? "left" : "right"}`; n.el.classList.toggle("sel", sel);
    n.ln.setAttribute("points", `${ax},${y + 8} ${ax + (left ? 18 : -18)},${y + 8} ${o.p.x},${o.p.y}`); n.ln.setAttribute("stroke", sel ? "#f5c451" : "rgba(255,255,255,.5)"); n.ln.style.opacity = vis;
    n.dot.setAttribute("cx", o.p.x); n.dot.setAttribute("cy", o.p.y); n.dot.style.opacity = vis;
  }
}

// ---------- selection ----------
function select(id) {
  S.selected = id;
  const c = S.model.components.find((x) => x.id === id), card = $("card");
  if (!c) { card.style.display = "none"; S.model.entries.forEach((e) => (e.pulled = null)); emit({ model: S.modelId, selected: null }); return; }
  const p = c.parts[0];
  $("cname").textContent = c.name; $("cfn").textContent = c.fn || "No curated description for this component (insufficient evidence).";
  $("cwarn").textContent = p.safety ? "Professional inspection recommended." : ""; $("cmeta").textContent = `${p.system} · layer ${p.layer} · condition: not assessed (no inspection evidence in this view)`;
  card.style.display = "block"; emit({ model: S.modelId, selected: id, system: p.system });
}
function nearest(px, py, list, max) { let best = null, bd = max; for (const o of list) { const d = Math.hypot(o.p.x - px, o.p.y - py); if (d < bd) { bd = d; best = o.n.c.id; } } return best; }

// ---------- gestures -> state ----------
function handleHands(lms) { S.hands = lms; S.handsT = performance.now(); S.handsOK = true; }
function applyGestures(px) {
  const fresh = performance.now() - S.handsT < 350 && S.hands.length > 0, aspect = (video.videoWidth || 16) / (video.videoHeight || 9), sens = SENSITIVITY[S.sens];
  S.usingHand = fresh;
  if (!fresh) { S.pose = "none"; S.zoom = zoomT.update([], aspect); peaceGate.step(false, 0); snapGate.step(false, 0); return; }
  const cls = S.hands.map((h) => classify(h, aspect, sens)), main = S.hands[0], c0 = cls[0];
  S.pose = c0.pose; S.openness = S.hands.length > 1 ? (cls[0].openness + cls[1].openness) / 2 : c0.openness;
  S.zoom = S.hands.length > 1 ? zoomT.update(S.hands, aspect, S.zoom) : zoomT.update([], aspect);
  if (peaceGate.step(cls.some((c) => c.pose === "peace"), S.raw)) { S.events.peace++; nextModel(); }
  if (snapGate.step(cls.some((c) => c.pose === "snap"), S.raw)) { S.events.snap++; S.dissolveTarget = S.dissolveTarget ? 0 : 1; toast(S.dissolveTarget ? "Snap — particles summoned" : "Snap — formed", 1800); }
  if (c0.pose === "fist") S.dissolveTarget = 0;
  const r = roll(main), pc = palmCenter(main);
  if (!S.handActive) S.yawBias = S.yaw.v - r * 2.2;
  S.yaw.to(r * 2.2 + S.yawBias, S.d60); S.tilt.to(clamp((0.6 - pc.y) * 1.6, -0.6, 0.8) + 0.2, S.d60);
  S.handActive = true;
  const tip = videoToStage(main[LM.INDEX_TIP].x, main[LM.INDEX_TIP].y);
  if (c0.pose === "point" || c0.pose === "pinch") {
    S.hover = nearest(tip.x, tip.y, px, 70);
    if (c0.pose === "pinch" && S.hover) {
      if (S.selected !== S.hover) select(S.hover);
      const mid = videoToStage((main[LM.THUMB_TIP].x + main[LM.INDEX_TIP].x) / 2, (main[LM.THUMB_TIP].y + main[LM.INDEX_TIP].y) / 2);
      const local = S.model.root.worldToLocal(ndcToWorld(mid.x, mid.y));
      S.model.entries.filter((e) => e.part.id === S.selected).forEach((e) => (e.pulled = local));
    }
  } else { S.hover = null; S.model.entries.forEach((e) => (e.pulled = null)); }
}

// ---------- hand overlay ----------
function drawHands() {
  hctx.clearRect(0, 0, W, H);
  if (!S.tools.skeleton || performance.now() - S.handsT > 350) return;
  const aspect = (video.videoWidth || 16) / (video.videoHeight || 9);
  for (const h of S.hands) {
    const P = h.map((l) => videoToStage(l.x, l.y)); hctx.lineWidth = 2; hctx.strokeStyle = "rgba(245,196,81,.9)"; hctx.beginPath();
    for (const [a, b] of CONN) { hctx.moveTo(P[a].x, P[a].y); hctx.lineTo(P[b].x, P[b].y); } hctx.stroke();
    P.forEach((p, i) => { hctx.fillStyle = "#fff"; hctx.beginPath(); hctx.arc(p.x, p.y, [4, 8, 12, 16, 20].includes(i) ? 4 : 2.5, 0, 7); hctx.fill(); });
    const c = palmCenter(h), pc = videoToStage(c.x, c.y), rad = Math.hypot(P[0].x - P[9].x, P[0].y - P[9].y) * 3.4, op = classify(h, aspect, SENSITIVITY[S.sens]).openness;
    hctx.strokeStyle = "rgba(245,196,81,.25)"; hctx.lineWidth = 2; hctx.beginPath(); hctx.arc(pc.x, pc.y, rad, 0, 6.2832); hctx.stroke();
    hctx.strokeStyle = "rgba(245,196,81,.85)"; hctx.lineWidth = 3; hctx.beginPath(); hctx.arc(pc.x, pc.y, rad, -Math.PI / 2, -Math.PI / 2 + op * 6.2832); hctx.stroke();
  }
  if (S.hands.length > 1) {
    const a = videoToStage(S.hands[0][0].x, S.hands[0][0].y), b = videoToStage(S.hands[1][0].x, S.hands[1][0].y);
    hctx.setLineDash([6, 6]); hctx.strokeStyle = "rgba(255,255,255,.55)"; hctx.beginPath(); hctx.moveTo(a.x, a.y); hctx.lineTo(b.x, b.y); hctx.stroke(); hctx.setLineDash([]);
    hctx.fillStyle = "#fff"; hctx.font = "11px sans-serif"; hctx.fillText(`zoom ${S.zoom.toFixed(2)}×`, (a.x + b.x) / 2 - 20, (a.y + b.y) / 2 - 8);
  }
}

// ---------- HUD ----------
let hudT = 0;
function updateHud(ex, diss, dt) {
  const op = S.usingHand ? S.openness : ex; $("opbar").style.width = op * 100 + "%"; $("opv").textContent = Math.round(op * 100) + "%";
  if (document.activeElement !== $("explode")) $("explode").value = Math.round(ex * 100);
  $("exv").textContent = Math.round(ex * 100) + "%";
  hudT += dt; if (hudT < 0.1) return; hudT = 0;
  const st = diss > 0.5 ? "DISSOLVED" : ex < 0.06 ? "FORMED" : ex > 0.92 ? "EXPLODED" : "EXPLODING", sc = $("scene"); sc.textContent = st; sc.classList.toggle("ok", st === "FORMED");
  $("handstate").textContent = S.usingHand ? (EMOJI[S.pose] || S.pose) + (S.hands.length > 1 ? " + ✋" : "") : (S.handsOK ? "No hand" : "No tracking");
  const on = (g, v) => document.querySelector(`#gestures li[data-g="${g}"]`)?.classList.toggle("on", !!v);
  on("fist", S.pose === "fist"); on("open", S.pose === "open"); on("point", S.pose === "point" || S.pose === "pinch"); on("peace", S.pose === "peace"); on("snap", S.pose === "snap");
  on("two", S.hands.length > 1 && S.usingHand); on("roll", S.usingHand);
  $("t1").textContent = `${S.fps.toFixed(0)} fps · ${Math.round(S.model.particles * S.q).toLocaleString()} particles${S.q < 1 ? " (LOD " + Math.round(S.q * 100) + "%)" : ""}`;
  $("t2").textContent = `cam ${S.camFps.toFixed(0)} fps · hands ${S.handStats ? S.handStats.ms.toFixed(0) + " ms" : "off"}`; $("t3").textContent = Math.abs(S.zoom - 1) > 0.02 ? `zoom ${S.zoom.toFixed(2)}×` : "";
  $("title").style.opacity = S.titleT > 0 ? 1 : 0;
}

// ---------- main loop ----------
function frame(now) {
  const raw = (now - S.last) / 1000, dt = Math.min(0.05, raw), d60 = Math.min(8, raw * 60); S.d60 = d60; S.raw = raw; S.last = now; S.fps = S.fps * 0.9 + (1 / Math.max(raw, 1e-3)) * 0.1;   // real elapsed time (dt is capped for physics, raw is not) S.titleT -= dt;
  if (!S.model) return requestAnimationFrame(frame);
  applyGestures(S.px);                                  // uses the previous frame's projected anchors (no second projection pass)
  if (!S.usingHand) { S.handActive = false; S.autoYaw += dt * 0.35; S.yaw.to(S.autoYaw, d60); S.tilt.to(0.25, d60); }
  const ex = S.explode.to(S.usingHand ? S.openness : S.manualExplode, d60), diss = S.dissolve.to(S.dissolveTarget, d60);
  const formed = 3.1 / S.model.radius, spread = 3.4 / (S.model.radius + EXPLODE_GAIN * S.model.maxOffset);   // keep the exploded view inside the frame
  S.scale.to(S.zoom * (formed + (spread - formed) * ex), d60);
  const free = $("panel").offsetWidth + 20;
  let target;
  if (S.usingHand) { const c = videoToStage(palmCenter(S.hands[0]).x, palmCenter(S.hands[0]).y); target = ndcToWorld(c.x, c.y - 0.12 * H); } else target = ndcToWorld(free + (W - free) / 2, H * 0.5);
  S.pos.lerp(target, 1 - Math.pow(1 - (S.usingHand ? 0.35 : 0.1), d60)); modelRoot.position.copy(S.pos); modelRoot.scale.setScalar(S.scale.v); modelRoot.rotation.set(S.tilt.v, S.yaw.v, 0, "XYZ");
  poseModel(S.model, { explode: ex, dissolve: diss, showParticles: S.tools.particles, showLines: S.tools.lines, selectedId: S.selected, time: now / 1000 });
  renderer.render(scene, camera);
  modelRoot.updateMatrixWorld(true); S.px = pixels(); updateLabels(S.px, ex, diss); drawHands(); updateHud(ex, diss, dt);
  if (S.adaptive) {                                       // adaptive particle LOD: shed particles when slow, restore when fast
    S.lowT = S.fps < 24 ? S.lowT + raw : 0; S.hiT = S.fps > 50 ? S.hiT + raw : 0;
    if (S.lowT > 2 && S.q > 0.3) { S.q = Math.max(0.3, S.q * 0.75); S.lowT = 0; setLOD(S.model, S.q); }
    else if (S.hiT > 5 && S.q < 1) { S.q = Math.min(1, S.q * 1.2); S.hiT = 0; setLOD(S.model, S.q); }
  }
  requestAnimationFrame(frame);
}

// ---------- UI wiring ----------
function wire() {
  $("explode").addEventListener("input", (e) => { S.manualExplode = e.target.value / 100; });
  $("sens").onchange = (e) => (S.sens = e.target.value);
  $("bsnap").onclick = () => (S.dissolveTarget = 1); $("bform").onclick = () => { S.dissolveTarget = 0; S.manualExplode = 0; };
  document.querySelectorAll("#tools button").forEach((b) => (b.onclick = () => {
    const t = b.dataset.t;
    if (t === "full") { document.fullscreenElement ? document.exitFullscreen() : stage.requestFullscreen?.(); return; }
    S.tools[t] = !S.tools[t]; b.classList.toggle("on", S.tools[t]);
    if (t === "mirror") video.style.transform = S.tools.mirror ? "scaleX(-1)" : "none";
    if (t === "video") video.style.visibility = S.tools.video ? "visible" : "hidden";
    if (t === "help") $("gestures").style.display = S.tools.help ? "" : "none";
  }));
  video.style.transform = "scaleX(-1)";
  addEventListener("keydown", (e) => { const k = e.key.toLowerCase(); if (k === "s") S.dissolveTarget = 1; if (k === "f") { S.dissolveTarget = 0; S.manualExplode = 0; } if (k === "n") nextModel(); if (k === "e") S.manualExplode = S.manualExplode > 0.5 ? 0 : 1; });
  let drag = null;
  glc.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, moved: false }; glc.setPointerCapture(e.pointerId); });
  glc.addEventListener("pointermove", (e) => {
    const r = glc.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    if (drag && !S.usingHand) { const dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (Math.hypot(dx, dy) > 3) drag.moved = true; S.autoYaw += dx * 0.01; S.tilt.v = clamp(S.tilt.v + dy * 0.005, -0.8, 1.1); drag.x = e.clientX; drag.y = e.clientY; }
    else if (!S.usingHand && S.model) S.hover = nearest(x, y, S.px, 36);
  });
  glc.addEventListener("pointerup", (e) => {
    if (drag && !drag.moved && S.model) { const r = glc.getBoundingClientRect(); select(nearest(e.clientX - r.left, e.clientY - r.top, S.px, 48)); }
    drag = null;
  });
  glc.addEventListener("wheel", (e) => { if (S.usingHand) return; e.preventDefault(); S.zoom = clamp(S.zoom * (e.deltaY < 0 ? 1.08 : 0.92), 0.4, 3); zoomT.zoom = S.zoom; }, { passive: false });
}

async function startCamera() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "user" }, audio: false });
    video.srcObject = stream; await video.play(); S.camOK = true;
    if (video.requestVideoFrameCallback) { let c = 0, t0 = performance.now(); const cb = () => { c++; const n = performance.now(); if (n - t0 > 1000) { S.camFps = (c * 1000) / (n - t0); c = 0; t0 = n; } video.requestVideoFrameCallback(cb); }; video.requestVideoFrameCallback(cb); }
  } catch (e) { toast("Camera unavailable (" + (e.name || "error") + "). Mouse controls are active: drag = rotate, wheel = zoom, slider = explode."); return; }
  try { S.handStats = await startHands(video, handleHands, { complexity: Q.get("complexity") === "1" ? 1 : 0 }); }
  catch (e) { console.error(e); toast("Hand tracking could not start: " + e.message + ". Mouse controls are active."); }
}

async function init(payload) {
  if (S.payload && S.payload.version === payload.version) { if (payload.initial && payload.select_initial_token !== S.token) { S.token = payload.select_initial_token; setModel(payload.initial, true); } return; }
  S.payload = payload; S.token = payload.select_initial_token; resize(); wire(); renderGroups(); setModel(payload.initial || payload.models[0].id, true);
  if (inStreamlit) post("streamlit:setFrameHeight", { height: payload.settings?.height ?? 720 });
  requestAnimationFrame(frame);
  if (!Q.has("nocam")) startCamera();
  window.__vehicleiq = {
    S, setExplode: (v) => { S.manualExplode = v; }, setModel: (id) => setModel(id), select, setDissolve: (v) => (S.dissolveTarget = v), nextModel,
    injectHands: (lms) => { S.hands = lms; S.handsT = performance.now() + 1e9; S.handsOK = true; },   // test hook: feed landmark sets (bypasses the camera)
    clearHands: () => { S.hands = []; S.handsT = 0; },
  };
  window.__vehicleiqReady = true;
}

if (inStreamlit) {
  window.addEventListener("message", (e) => { if (e.data?.type === "streamlit:render") init(e.data.args.payload); });
  post("streamlit:componentReady", { apiVersion: 1 });
} else {
  (window.__VEHICLEIQ_PAYLOAD__ ? Promise.resolve(window.__VEHICLEIQ_PAYLOAD__) : fetch(Q.get("payload") || "payload.json").then((r) => r.json())).then(init).catch((e) => toast("No payload: " + e.message, 20000));
}
