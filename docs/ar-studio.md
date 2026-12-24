# AR Studio — webcam, hand gestures, exploded 3D (the "WonderSnap-style" experience)

![AR Studio exploded](screenshots/ar_exploded.jpg)

## What it does
A full-bleed stage (Streamlit custom component) that mirrors the interaction in the reference recording:

| Gesture (MediaPipe Hands, in your browser) | Effect |
|---|---|
| **Fist** | assemble the vehicle ("Formed") |
| **Open hand, slowly** | explode into particle/wireframe parts in proportion to hand openness; leader-line labels fade in on both sides |
| **Twist / raise hand** | rotate (hand roll) and tilt (hand height) |
| **Two hands apart / together** | zoom 0.4×–3× (dashed line + live "zoom 1.35×" readout) |
| **Peace sign** (held ~0.3 s) | jump to the next model |
| **Point** | highlight the nearest part (gold) and its label |
| **Pinch** | pull the highlighted part out; opens its detail card |
| **Snap pose** (thumb touching middle finger) | dissolve into particles / re-form |

Other reference elements, all functional: left HUD (scene + hand state, sensitivity, openness bar, exploded slider, gesture list that lights up, Snap/Form), top-right telemetry (fps, particles, camera fps, hand-tracking ms, zoom), 8-button toolbar (particles, wireframe, labels, skeleton, mirror, camera, fullscreen, help), category tabs and model chips. Without a camera: drag = rotate, wheel = zoom, slider = explode, click = select; keys **S/F/N/E**.

## Every vehicle type has its own body
Earlier versions drew one generic box body for every car and bike. Now each type is generated from its own design data (`vehicleiq/data/styles.json`): side-profile polylines (nose, hood, cowl, belt line, roof, rear), width taper, wheelbase, wheel size and tyre width, ride height, rear style (notch / hatch / fastback / wagon / bed) and options such as the sports wing. `services/bodygen.py` lofts those into real meshes: body shell, hood, roof, trunk/tailgate, glass, doors, wheel-arch fenders, bumpers, lights, mirrors, cargo bed. Bikes get type-specific frames (twin-spar, cradle, backbone, trellis, underbone), tanks, seats, fairings, forks with their own rake, handlebars (clip-on, flat, pull-back, wide), engines (inline-4, V-twin, single, parallel twin, CVT, none) and exhausts.

![Cars by type](screenshots/ar_cars_by_type.jpg)
![Bikes by type](screenshots/ar_bikes_by_type.jpg)
![Side-view design sheet](screenshots/body_designs_side.jpg)

* **Measured, not assumed:** `docs/generalization.md` (generated) lists each type's length × width × height, e.g. hatchback 4.05 m long vs pickup 5.35 m; sports car ≈1.19 m tall vs pickup ≈1.88 m; scooter wheelbase < commuter < sport < adventure < cruiser. `tests/test_bodygen.py` fails if any two vehicle types share a silhouette.
* **Capability-driven parts:** a pickup gets a `cargo_bed` (capability `pickup_bed`), sport bike/adventure/scooter get a `fairing`, an EV has no engine/exhaust/fuel system, an electric bike has no tank or engine, and the Unknown Car/Bike show only universal parts in a neutral grey design.
* **New vehicle = metadata only:** add `"style": "suv"` (or omit it to fall back to `body_type`, then to the neutral generic design) in a registry JSON. To add a *new design*, add an entry to `styles.json`; no code changes.
* The same meshes feed the Plotly 3D Garage and the AR stage (single source of truth).

## Why it works for *every* vehicle
Models are not hand-authored per car. `vehicleiq/services/ar_scene.py` resolves each vehicle's capabilities and emits only parts whose component is *applicable/optional* — an EV gets a battery/motor and no engine, a scooter has no clutch, and the two **Unknown Car / Unknown Bike** models (Generic Vehicle Mode) show only universal parts. Labels and descriptions come from the knowledge graph/ontology; subtitles use only registry metadata (no invented dimensions or specs). A new registry JSON automatically gets an AR model.

## Architecture
```
frontend_ar/src   gestures.js (pure, Node-tested) · layout.js (pure) · scene.js (three.js particles+wireframe+dissolve shader) · hands.js (MediaPipe) · main.js
   └─ npm run build → vehicleiq/ui/ar_component/{index.html, ar.js, mediapipe/*}   (committed; users need no Node)
vehicleiq/services/ar_scene.py   capability-resolved JSON payload (stdlib)
vehicleiq/ui/ar_component.py     declare_component wrapper;  views/ar_studio.py  page + Python-side detail panel
```
* **Privacy:** getUserMedia + MediaPipe run entirely in the browser; the hand model/WASM are bundled (no CDN, no upload). Only `{model, selected component}` events go back to Python.
* **Efficiency work (this version):** compact quantised meshes (int16 + uint16, ≈6 bytes/vertex; ≈50 KB per model, ≈700 KB for all 14) with part-centred coordinates; mesh generation cached per (type, wanted parts) with `lru_cache` (all 14 models ≈125 ms cold); label anchors projected once per frame instead of twice, with component→mesh lookups resolved once; **adaptive particle LOD** (draw-range subset, no rebuild) when fps < 24 and restore when > 50; hold-time gestures and easing are time-based so a slow device behaves like a fast one.
* **Performance design:** one draw call per part; per-model cache (switching a built model ≈ 0.5 ms); time-based easing (frame-rate independent); detection loop never queues frames; particle budget slider / auto 25k on narrow screens.
* **Rebuild:** `cd frontend_ar && npm install && npm run build` · tests: `npm test` · browser E2E (needs a Chromium; uses `@sparticuz/chromium`): `npm run e2e`-style scripts in `frontend_ar/e2e/`.

## Verification evidence (this build)
| Check | Result |
|---|---|
| Gesture/layout unit tests (Node) | 18 pass (synthetic hands: open, fist, peace, point, pinch, snap, roll, zoom, time-based gating, frame-rate-independent easing) |
| Browser E2E, synthetic hands injected into the live app (Chromium, WebGL2) | 10/10 pass: open→explode, fist→assemble, partial openness→proportional, peace→next model, two hands→zoom 1.5×, snap→dissolve, fist→re-form, hand lost→mouse fallback, part card + safety notice |
| Real camera stream + real MediaPipe model (reference video as fake webcam) | Three idle-machine runs: 46, 77 and 68 frames processed, hands detected in 3, 3 and 4 frames; one run classified a fist and reached openness 0.87 → explode 61%. Sparse by nature: the input is a screen recording with another app's overlays, and software GL ran the tracker at ≈0.3–0.6 fps. A run under CPU contention processed only 18 frames and found no hands — reported, not hidden |
| Real Streamlit server + Chromium | 7/7 pass: iframe loads, camera permitted, stream starts, MediaPipe WASM served by Streamlit, component→Python event updates the page, model switch, no page errors |
| Model build time (60k particles, richer meshes, software GL machine) | ≈170–200 ms uncached, ≈0.7 ms cached |
| Adaptive LOD | verified: started at 90k particles on a slow renderer and settled at 32 % (≈28k) within 14 s; telemetry shows "LOD 32%" |
| Plotly 3D Garage on the new meshes | rendered in Chromium for pickup, cruiser, sports (X-ray) and an exploded sedan — see `screenshots/garage_3d_by_type.jpg` |

## Honest limitations
* **Not measured on real GPUs or phones.** The headless test browser uses software WebGL (≈26 fps at 60k particles; MediaPipe ≈1–2.5 s/frame there). Expect far better on real hardware, but no figure is claimed.
* **Gesture thresholds are geometric heuristics** validated on synthetic hands and a short real clip, not tuned on a hand-pose dataset. Use the sensitivity selector; tune `SENSITIVITY` in `gestures.js`.
* **MediaPipe "Solutions" (legacy) runtime** is bundled because it ships its model inside the npm package (offline). Google has moved to the Tasks API; migrating needs the `hand_landmarker.task` file.
* The **snap** gesture is a pose (thumb–middle touch), not sound detection. Pinch-to-pull and point-to-select were verified with synthetic poses plus a programmatic select, not on live video.
* Geometry is generated and **stylised** (lofted panels, tubes, tori), not CAD-accurate or licensed manufacturer shapes: types are recognisable by silhouette and proportions, not by brand. No wheel-arch cut-outs or interiors. A GLB-per-vehicle path is not wired into AR Studio.
* Needs WebGL2, camera permission, and HTTPS (or localhost) for getUserMedia. On Streamlit Community Cloud / Hugging Face Spaces the iframe camera permission and the 24 MB static runtime are **unverified there**.
