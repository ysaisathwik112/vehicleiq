// Shared helpers for browser E2E: static server for the built component + headless Chromium launcher.
import http from "node:http";
import { readFileSync, existsSync, statSync } from "node:fs";
import { extname, join, resolve } from "node:path";
import chromium from "@sparticuz/chromium";
import puppeteer from "puppeteer-core";
const MIME = { ".html": "text/html", ".js": "text/javascript", ".wasm": "application/wasm", ".json": "application/json", ".data": "application/octet-stream", ".tflite": "application/octet-stream", ".binarypb": "application/octet-stream" };
export function serve(dir, payloadFile, port = 0) {
  const root = resolve(dir);
  const srv = http.createServer((req, res) => {
    const u = new URL(req.url, "http://x"); let p = u.pathname === "/" ? "/index.html" : u.pathname;
    const f = p === "/payload.json" ? payloadFile : join(root, p);
    if (!f.startsWith(root) && f !== payloadFile || !existsSync(f) || statSync(f).isDirectory()) { res.writeHead(404); return res.end("nf"); }
    res.writeHead(200, { "content-type": MIME[extname(f)] || "application/octet-stream", "cache-control": "no-store" }); res.end(readFileSync(f));
  });
  return new Promise((ok) => srv.listen(port, "127.0.0.1", () => ok({ srv, url: `http://127.0.0.1:${srv.address().port}` })));
}
export async function launch({ fakeVideo = null, w = 1280, h = 720 } = {}) {
  const args = [...chromium.args, "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--use-fake-ui-for-media-stream",
    "--autoplay-policy=no-user-gesture-required", `--window-size=${w},${h}`];
  if (fakeVideo) args.push("--use-fake-device-for-media-stream", `--use-file-for-fake-video-capture=${fakeVideo}`);
  return puppeteer.launch({ executablePath: await chromium.executablePath(), headless: "shell", args, defaultViewport: { width: w, height: h } });
}
