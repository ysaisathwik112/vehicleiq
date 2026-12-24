// Pure hand-gesture logic on MediaPipe's 21 normalised landmarks. No DOM, no three.js -> unit-testable in Node.
export const LM = { WRIST: 0, THUMB_IP: 3, THUMB_TIP: 4, INDEX_MCP: 5, INDEX_TIP: 8, MIDDLE_MCP: 9, MIDDLE_TIP: 12, RING_TIP: 16, PINKY_MCP: 17, PINKY_TIP: 20 };
const FINGERS = { index: [8, 5], middle: [12, 9], ring: [16, 13], pinky: [20, 17] }; // [tip, mcp]
// Ratio |tip - wrist| / palmSize: ~0.9-1.2 when curled, ~1.8-2.0 when extended.
export const SENSITIVITY = {
  forgiving: { lo: 1.05, hi: 1.65, pinch: 0.42 },
  standard: { lo: 1.2, hi: 1.8, pinch: 0.34 },
  strict: { lo: 1.35, hi: 1.92, pinch: 0.26 },
};
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
export const smoothstep = (a, b, v) => { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
export const lerp = (a, b, t) => a + (b - a) * t;
export function dist(a, b, aspect = 1) { return Math.hypot((a.x - b.x) * aspect, a.y - b.y); }
export const palmSize = (lm, aspect) => Math.max(1e-6, dist(lm[LM.WRIST], lm[LM.MIDDLE_MCP], aspect));

export function fingerRatios(lm, aspect = 1) {
  const p = palmSize(lm, aspect), out = {};
  for (const [name, [tip]] of Object.entries(FINGERS)) out[name] = dist(lm[tip], lm[LM.WRIST], aspect) / p;
  return out;
}
export function openness(lm, aspect = 1, sens = SENSITIVITY.standard) {
  const r = fingerRatios(lm, aspect), vals = Object.values(r).map((x) => clamp((x - sens.lo) / (sens.hi - sens.lo), 0, 1));
  return vals.reduce((a, b) => a + b, 0) / vals.length;
}
export function pinchRatio(lm, aspect = 1) { return dist(lm[LM.THUMB_TIP], lm[LM.INDEX_TIP], aspect) / palmSize(lm, aspect); }
export function snapRatio(lm, aspect = 1) { return dist(lm[LM.THUMB_TIP], lm[LM.MIDDLE_TIP], aspect) / palmSize(lm, aspect); }
/** Image-plane roll of the hand, radians; 0 = fingers pointing up, positive = leaning to the image's right. */
export function roll(lm) { const w = lm[LM.WRIST], m = lm[LM.MIDDLE_MCP]; return Math.atan2(m.x - w.x, -(m.y - w.y)); }
export function palmCenter(lm) { const a = lm[LM.WRIST], b = lm[LM.MIDDLE_MCP], c = lm[LM.INDEX_MCP], d = lm[LM.PINKY_MCP]; return { x: (a.x + b.x + c.x + d.x) / 4, y: (a.y + b.y + c.y + d.y) / 4 }; }

/** Classify one hand. Returns {pose, openness, ratios, pinch, snap}. pose in fist|open|peace|point|pinch|snap|moving */
export function classify(lm, aspect = 1, sens = SENSITIVITY.standard) {
  const r = fingerRatios(lm, aspect), op = openness(lm, aspect, sens), pinch = pinchRatio(lm, aspect), snap = snapRatio(lm, aspect);
  const ext = (k) => r[k] >= sens.lo + 0.7 * (sens.hi - sens.lo), cur = (k) => r[k] <= sens.lo + 0.35 * (sens.hi - sens.lo);
  let pose = "moving";
  if (pinch < sens.pinch && !cur("middle") && (ext("middle") || ext("ring") || ext("pinky"))) pose = "pinch";
  else if (snap < sens.pinch && cur("ring") && cur("pinky") && !cur("index")) pose = "snap";
  else if (ext("index") && ext("middle") && cur("ring") && cur("pinky")) pose = "peace";
  else if (ext("index") && cur("middle") && cur("ring") && cur("pinky")) pose = "point";
  else if (op < 0.2) pose = "fist";
  else if (op > 0.65) pose = "open";
  return { pose, openness: op, ratios: r, pinch, snap };
}

/** Fires once after the pose has been held for `hold` seconds, then stays quiet for `cooldown` seconds. Time-based, so it behaves the
 *  same at 5 fps and 60 fps. step(active, dt) with dt in seconds. */
export class Gate {
  constructor(hold = 0.35, cooldown = 1.5) { this.hold = hold; this.cooldown = cooldown; this.held = 0; this.wait = 0; }
  step(active, dt = 1 / 60) {
    if (this.wait > 1e-9) { this.wait -= dt; this.held = 0; return false; }
    this.held = active ? this.held + dt : 0;
    if (this.held >= this.hold - 1e-9) { this.held = 0; this.wait = this.cooldown; return true; }
    return false;
  }
}
/** Two-hand zoom: ratio of current wrist distance to the distance when both hands first appeared. */
export class ZoomTracker {
  constructor(min = 0.4, max = 3) { this.min = min; this.max = max; this.base = null; this.zoom0 = 1; this.zoom = 1; }
  update(hands, aspect, current = this.zoom) {
    if (!hands || hands.length < 2) { this.base = null; return this.zoom; }
    const d = dist(hands[0][LM.WRIST], hands[1][LM.WRIST], aspect);
    if (this.base === null) { this.base = Math.max(d, 1e-3); this.zoom0 = current; }
    this.zoom = clamp(this.zoom0 * (d / this.base), this.min, this.max);
    return this.zoom;
  }
}
/** Exponential smoothing that is independent of frame rate: `k` is the fraction closed per 1/60 s; `dt60` = elapsed time in 1/60 s units. */
export class Ease { constructor(v = 0, k = 0.18) { this.v = v; this.k = k; } to(t, dt60 = 1) { this.v += (t - this.v) * (1 - Math.pow(1 - this.k, dt60)); return this.v; } }
