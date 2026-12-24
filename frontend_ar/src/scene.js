import * as THREE from "three";
import { MeshSurfaceSampler } from "three/examples/jsm/math/MeshSurfaceSampler.js";
import { explodeVectors, groupByComponent } from "./layout.js";

const VERT = `
attribute vec3 aRand; attribute vec3 aColor;
uniform float uDissolve, uSize, uPx, uTime, uTintAmt; uniform vec3 uTint;
varying vec3 vCol; varying float vA;
void main(){
  vec3 p = position + aRand * uDissolve * 2.4 + aRand.zxy * sin(uTime * 1.6 + aRand.x * 6.0) * 0.05 * uDissolve;
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = clamp(uSize * uPx * (1.0 + 0.7 * uDissolve) / -mv.z, 1.5, 12.0);
  vCol = mix(aColor, uTint, uTintAmt);
  vA = 1.0 - 0.7 * uDissolve;
}`;
const FRAG = `
varying vec3 vCol; varying float vA;
void main(){
  vec2 c = gl_PointCoord - 0.5; float d = length(c);
  if (d > 0.5) discard;
  float a = smoothstep(0.5, 0.0, d) * vA;
  gl_FragColor = vec4(vCol * 1.25, a);
}`;

export const EXPLODE_GAIN = 1.25;
const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0)).buffer;
/** Decode a part's quantised mesh (int16 xyz / uint16 indices, part-centred) into a BufferGeometry. */
export function geometryFor(p) {
  const v = new Int16Array(bytes(p.v)), f = new Uint16Array(bytes(p.f)), pos = new Float32Array(v.length);
  for (let i = 0; i < v.length; i++) pos[i] = v[i] / p.q;
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setIndex(new THREE.BufferAttribute(f, 1)); g.computeVertexNormals();
  return g;
}
function area(geo) {
  const pos = geo.attributes.position, idx = geo.index, a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(); let s = 0;
  const n = idx ? idx.count : pos.count;
  for (let i = 0; i < n; i += 3) {
    const [i0, i1, i2] = idx ? [idx.getX(i), idx.getX(i + 1), idx.getX(i + 2)] : [i, i + 1, i + 2];
    a.fromBufferAttribute(pos, i0); b.fromBufferAttribute(pos, i1); c.fromBufferAttribute(pos, i2);
    s += b.sub(a).cross(c.sub(a)).length() / 2;
  }
  return s;
}

/** Build one vehicle model: per-part particle cloud + wireframe, grouped by component, with explode vectors and label anchors. */
export function buildModel(spec, budget, pixelRatio) {
  const root = new THREE.Group(), uniforms = { uTime: { value: 0 } };
  const geos = spec.parts.map(geometryFor), areas = geos.map((g) => Math.sqrt(area(g))), total = areas.reduce((a, b) => a + b, 0) || 1;   // sqrt weighting: small parts keep dense clouds
  const vecs = explodeVectors(spec.parts), entries = [];
  const bbox = new THREE.Box3();
  let particles = 0;
  spec.parts.forEach((p, i) => {
    const g = new THREE.Group(); g.position.set(...p.pos);
    const mesh = new THREE.Mesh(geos[i], new THREE.MeshBasicMaterial({ visible: false }));   // invisible, used for raycasting
    const n = Math.max(80, Math.round((budget * areas[i]) / total));
    const sampler = new MeshSurfaceSampler(mesh).build();
    const pos = new Float32Array(n * 3), col = new Float32Array(n * 3), rnd = new Float32Array(n * 3), v = new THREE.Vector3(), base = new THREE.Color(p.color), c = new THREE.Color();
    for (let k = 0; k < n; k++) {
      sampler.sample(v); pos.set([v.x, v.y, v.z], k * 3);
      c.copy(base).multiplyScalar(1.0 + Math.random() * 0.6); if (Math.random() < 0.12) c.lerp(new THREE.Color("#ffffff"), 0.6);
      col.set([c.r, c.g, c.b], k * 3);
      const d = new THREE.Vector3(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).normalize().multiplyScalar(0.4 + Math.random());
      rnd.set([d.x, d.y, d.z], k * 3);
    }
    const pg = new THREE.BufferGeometry(); pg.setAttribute("position", new THREE.BufferAttribute(pos, 3)); pg.setAttribute("aColor", new THREE.BufferAttribute(col, 3)); pg.setAttribute("aRand", new THREE.BufferAttribute(rnd, 3));
    const pm = new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { uDissolve: { value: 0 }, uSize: { value: 26 }, uPx: { value: pixelRatio }, uTime: uniforms.uTime, uTint: { value: new THREE.Color("#ffd166") }, uTintAmt: { value: 0 } } });
    const points = new THREE.Points(pg, pm); points.frustumCulled = false;
    const lineGeo = p.wire ? new THREE.WireframeGeometry(geos[i]) : new THREE.EdgesGeometry(geos[i], 28);
    const lines = new THREE.LineSegments(lineGeo, new THREE.LineBasicMaterial({ color: new THREE.Color(p.color).lerp(new THREE.Color("#ffffff"), 0.35), transparent: true, opacity: 0.8, depthWrite: false }));
    g.add(points, lines, mesh); root.add(g); particles += n;
    const e = { part: p, group: g, points, lines, mesh, n, basePos: new THREE.Vector3(...p.pos), offset: new THREE.Vector3(...vecs[i]), pulled: null, tint: 0 };
    entries.push(e); bbox.expandByObject(g);
  });
  const sphere = bbox.getBoundingSphere(new THREE.Sphere());
  const maxOffset = Math.max(0, ...entries.map((e) => e.offset.length()));
  return { root, entries, uniforms, particles, maxOffset, radius: Math.max(sphere.radius, 0.5), center: sphere.center, components: groupByComponent(spec.parts), spec };
}

/** Level-of-detail: draw only a prefix of each (randomly ordered) particle cloud, i.e. a uniform subset. No rebuild needed. */
export function setLOD(m, q) {
  for (const e of m.entries) e.points.geometry.setDrawRange(0, Math.max(40, Math.floor(e.n * q)));
}

export function disposeModel(m) {
  m.root.traverse((o) => { o.geometry?.dispose?.(); if (o.material) (Array.isArray(o.material) ? o.material : [o.material]).forEach((x) => x.dispose()); });
}

/** Apply explode/dissolve/selection state to a built model. Called every frame. */
export function poseModel(m, { explode, dissolve, showParticles, showLines, selectedId, time }) {
  m.uniforms.uTime.value = time;
  for (const e of m.entries) {
    const sel = e.part.id === selectedId;
    e.group.position.copy(e.basePos).addScaledVector(e.offset, explode * EXPLODE_GAIN);
    if (sel && e.pulled) e.group.position.lerp(e.pulled, 0.35);
    const u = e.points.material.uniforms; u.uDissolve.value = dissolve; u.uTintAmt.value += ((sel ? 0.85 : 0) - u.uTintAmt.value) * 0.2;
    e.points.visible = showParticles; e.lines.visible = showLines && dissolve < 0.9;
    e.lines.material.opacity = (sel ? 1 : 0.75) * (1 - dissolve);
  }
}
