// Pure layout maths (no DOM / three.js): explode vectors and non-overlapping label placement.
export function explodeVectors(parts, spread = 1.6, lift = 0.5) {
  const n = parts.length || 1, c = [0, 0, 0];
  for (const p of parts) for (let i = 0; i < 3; i++) c[i] += p.pos[i] / n;
  const layers = [...new Set(parts.map((p) => p.layer))];
  return parts.map((p) => {
    let d = [p.pos[0] - c[0], p.pos[1] - c[1], p.pos[2] - c[2]];
    const len = Math.hypot(...d);
    d = len < 0.15 ? [0.0, 1.0, 0.0] : d.map((v) => v / len);
    const li = layers.indexOf(p.layer);
    // radial spread (x,z), vertical separation by layer, plus a small radial y component
    return [d[0] * spread * 1.1, (li - (layers.length - 1) / 2) * lift + d[1] * spread * 0.4, d[2] * spread * 1.3];
  });
}
/** items: [{id, y}]; returns {id: yPlaced} with >= minGap spacing inside [top, bottom]. */
export function placeLabels(items, top, bottom, minGap) {
  const s = [...items].sort((a, b) => a.y - b.y), out = {};
  let prev = top - minGap;
  for (const it of s) { const y = Math.max(it.y, prev + minGap); out[it.id] = y; prev = y; }
  const over = (s.length ? out[s[s.length - 1].id] : 0) - bottom;
  if (over > 0) { let next = bottom + minGap; for (let i = s.length - 1; i >= 0; i--) { out[s[i].id] = Math.min(out[s[i].id], next - minGap); next = out[s[i].id]; } }
  return out;
}
export function groupByComponent(parts) {
  const m = new Map();
  for (const p of parts) { if (!m.has(p.id)) m.set(p.id, { id: p.id, name: p.name, fn: p.fn, parts: [] }); m.get(p.id).parts.push(p); }
  return [...m.values()];
}
