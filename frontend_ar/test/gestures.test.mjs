import test from "node:test";
import assert from "node:assert/strict";
import { classify, openness, roll, Gate, ZoomTracker, SENSITIVITY } from "../src/gestures.js";
import { explodeVectors, placeLabels, groupByComponent } from "../src/layout.js";

// Synthetic hand generator: wrist at `at`; palm size 0.1 (wrist -> middle MCP). curl in [0,1] per finger, 1 = curled.
function hand({ index = 0, middle = 0, ring = 0, pinky = 0, thumbToIndex = false, thumbToMiddle = false, rollRad = 0, at = [0.5, 0.8] } = {}) {
  const lm = Array.from({ length: 21 }, () => ({ x: 0, y: 0, z: 0 }));
  const rot = (x, y) => ({ x: at[0] + x * Math.cos(rollRad) + y * Math.sin(rollRad), y: at[1] - (y * Math.cos(rollRad) - x * Math.sin(rollRad)) });
  const set = (i, x, y) => { Object.assign(lm[i], rot(x, y)); };
  set(0, 0, 0);
  const cfg = { index: [5, 8, -0.035, index], middle: [9, 12, 0, middle], ring: [13, 16, 0.03, ring], pinky: [17, 20, 0.055, pinky] };
  for (const [, [mcp, tip, x, curl]] of Object.entries(cfg)) {
    const tipY = 0.19 - 0.105 * curl;                        // continuous: extended tip ratio 1.9 -> curled ~0.85 palm
    set(mcp, x, 0.1); set(mcp + 1, x, 0.1 + (tipY - 0.1) * 0.4); set(mcp + 2, x, 0.1 + (tipY - 0.1) * 0.7); set(tip, x, tipY);
  }
  set(1, -0.04, 0.03); set(2, -0.055, 0.05); set(3, -0.065, 0.07); set(4, -0.085, 0.09);
  if (thumbToIndex) set(4, lm[8].x - at[0], at[1] - lm[8].y + 0.004);
  if (thumbToMiddle) set(4, lm[12].x - at[0], at[1] - lm[12].y + 0.004);
  return lm;
}
const asp = 1;

test("open hand: high openness, pose open", () => { const c = classify(hand(), asp); assert.ok(c.openness > 0.9, c.openness); assert.equal(c.pose, "open"); });
test("fist: openness ~0, pose fist", () => { const c = classify(hand({ index: 1, middle: 1, ring: 1, pinky: 1 }), asp); assert.ok(c.openness < 0.1, c.openness); assert.equal(c.pose, "fist"); });
test("peace sign", () => assert.equal(classify(hand({ ring: 1, pinky: 1 }), asp).pose, "peace"));
test("pointing", () => assert.equal(classify(hand({ middle: 1, ring: 1, pinky: 1 }), asp).pose, "point"));
test("pinch (thumb-index touching, others open)", () => assert.equal(classify(hand({ thumbToIndex: true }), asp).pose, "pinch"));
test("snap pose (thumb-middle touching, ring+pinky curled)", () => assert.equal(classify(hand({ ring: 1, pinky: 1, index: 0.2, thumbToMiddle: true }), asp).pose, "snap"));
test("openness increases monotonically as fingers extend", () => {
  const v = [1, 0.75, 0.5, 0.25, 0].map((c) => openness(hand({ index: c, middle: c, ring: c, pinky: c }), asp));
  for (let i = 1; i < v.length; i++) assert.ok(v[i] > v[i - 1], v.join());
});
test("sensitivity changes thresholds (forgiving reads half-open as more open than strict)", () => {
  const h = hand({ index: 0.5, middle: 0.5, ring: 0.5, pinky: 0.5 });
  assert.ok(openness(h, asp, SENSITIVITY.forgiving) > openness(h, asp, SENSITIVITY.strict));
});
test("aspect ratio is handled (wide frames)", () => { const h = hand(); assert.ok(openness(h, 1.78) >= 0 && openness(h, 1.78) <= 1); });
test("roll: 0 upright, sign follows lean", () => {
  assert.ok(Math.abs(roll(hand())) < 1e-6);
  assert.ok(roll(hand({ rollRad: 0.4 })) > 0.3 && roll(hand({ rollRad: -0.4 })) < -0.3);
});
test("Gate is time-based: fires after the hold time, then respects the cooldown (seconds)", () => {
  const g = new Gate(0.03, 0.05), fired = [];
  for (let i = 0; i < 20; i++) fired.push(g.step(true, 0.01));
  assert.deepEqual(fired.map((x, i) => (x ? i : -1)).filter((i) => i >= 0), [2, 10, 18]);   // 3 steps of 10 ms to fire, then 50 ms quiet
  assert.equal(new Gate(0.03, 0.05).step(false, 0.01), false);
});
test("Gate gives the same wall-clock behaviour at 10 fps and 60 fps", () => {
  const firesAt = (fps) => { const g = new Gate(0.35, 1.5); for (let i = 0; i < fps * 3; i++) if (g.step(true, 1 / fps)) return +((i + 1) / fps).toFixed(2); return null; };
  assert.ok(Math.abs(firesAt(10) - firesAt(60)) <= 0.11, [firesAt(10), firesAt(60)].join());
  assert.ok(firesAt(5) <= 0.5);                                   // even a 5 fps device recognises a 0.35 s hold
});
test("Gate resets when the pose is interrupted", () => { const g = new Gate(0.03, 0); g.step(true, 0.01); g.step(true, 0.01); g.step(false, 0.01); assert.equal(g.step(true, 0.01), false); });
test("ZoomTracker: hands apart zooms in, together zooms out, clamped, resets when a hand leaves", () => {
  const z = new ZoomTracker(); const H = (x1, x2) => [hand({ at: [x1, 0.8] }), hand({ at: [x2, 0.8] })];
  assert.equal(z.update(H(0.4, 0.6), asp), 1);
  assert.ok(z.update(H(0.3, 0.7), asp) > 1.9);
  assert.ok(z.update(H(0.45, 0.55), asp) < 0.6);
  assert.equal(z.update(H(0.0, 1.0), asp), 3);               // clamp max
  z.update([hand()], asp); assert.equal(z.base, null);
  const z2 = new ZoomTracker(); z2.zoom = 1.35; assert.equal(z2.update(H(0.4, 0.6), asp, 1.35), 1.35); // continues from current zoom
});
const parts = [
  { id: "wheel", name: "Wheels", fn: "x", layer: "Wheels", pos: [1.3, 0.3, 0.9] }, { id: "wheel", name: "Wheels", fn: "x", layer: "Wheels", pos: [-1.3, 0.3, -0.9] },
  { id: "body", name: "Body", fn: "y", layer: "Body", pos: [0, 0.75, 0] }, { id: "engine", name: "Engine", fn: "z", layer: "Powertrain", pos: [1.4, 0.5, 0] },
];
test("explode vectors: finite, outward, layered", () => {
  const v = explodeVectors(parts); assert.equal(v.length, 4); v.flat().forEach((n) => assert.ok(Number.isFinite(n)));
  assert.ok(v[0][0] > 0 && v[1][0] < 0);                     // opposite wheels move apart
  assert.notEqual(v[2][1], v[3][1]);                          // different layers separate vertically
  assert.deepEqual(explodeVectors([]), []);
});
test("label placement never overlaps and stays in bounds", () => {
  const items = Array.from({ length: 12 }, (_, i) => ({ id: "l" + i, y: 100 + (i % 3) * 4 }));
  const out = placeLabels(items, 60, 560, 30); const ys = Object.values(out).sort((a, b) => a - b);
  for (let i = 1; i < ys.length; i++) assert.ok(ys[i] - ys[i - 1] >= 30 - 1e-9);
  assert.ok(ys[0] >= 60 - 1e-9 && ys.at(-1) <= 560 + 1e-9);
  const crowded = Array.from({ length: 10 }, (_, i) => ({ id: "c" + i, y: 540 + i }));
  const o2 = Object.values(placeLabels(crowded, 60, 560, 30)).sort((a, b) => a - b);
  assert.ok(o2.at(-1) <= 560 + 1e-9);
});
test("groupByComponent merges instances (4 wheels -> 1 label)", () => { const g = groupByComponent(parts); assert.equal(g.length, 3); assert.equal(g.find((x) => x.id === "wheel").parts.length, 2); });
import { Ease } from "../src/gestures.js";
test("Ease is frame-rate independent (same wall-clock time -> same value at 15, 30 and 60 fps)", () => {
  const run = (fps) => { const e = new Ease(0, 0.14); for (let i = 0; i < fps; i++) e.to(1, 60 / fps); return e.v; };   // 1 second
  const a = run(15), b = run(30), c = run(60);
  assert.ok(Math.abs(a - c) < 1e-9 && Math.abs(b - c) < 1e-9, [a, b, c].join());
  assert.ok(c > 0.99);
});
