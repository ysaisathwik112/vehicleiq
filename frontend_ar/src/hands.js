// MediaPipe Hands (legacy Solutions build, bundled offline in ./mediapipe). Processing is 100% local to the browser.
function loadScript(src) {
  return new Promise((res, rej) => { const s = document.createElement("script"); s.src = src; s.onload = res; s.onerror = () => rej(new Error("Failed to load " + src)); document.head.appendChild(s); });
}
export async function startHands(video, onResults, { base = "mediapipe/", complexity = 0, minDetect = 0.6, minTrack = 0.5 } = {}) {
  await loadScript(base + "hands.js");
  if (!window.Hands) throw new Error("MediaPipe Hands did not initialise");
  const hands = new window.Hands({ locateFile: (f) => base + f });
  hands.setOptions({ maxNumHands: 2, modelComplexity: complexity, minDetectionConfidence: minDetect, minTrackingConfidence: minTrack, selfieMode: false });
  const stats = { ms: 0, fps: 0, frames: 0, detected: 0, running: true };
  hands.onResults((r) => { const l = r.multiHandLandmarks || []; if (l.length) stats.detected++; onResults(l); });
  let busy = false, last = performance.now(), count = 0;
  const loop = async () => {
    if (!stats.running) return;
    if (!busy && video.readyState >= 2 && video.videoWidth > 0) {
      busy = true; const t = performance.now();
      try { await hands.send({ image: video }); } catch (e) { console.warn("hands.send failed", e); }
      stats.ms = stats.ms * 0.8 + (performance.now() - t) * 0.2; stats.frames++; count++; busy = false;
      const now = performance.now(); if (now - last > 1000) { stats.fps = (count * 1000) / (now - last); count = 0; last = now; }
    }
    requestAnimationFrame(loop);
  };
  await hands.initialize();
  loop();
  return stats;
}
