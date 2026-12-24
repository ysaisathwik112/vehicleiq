"""Optional YOLOv8-format ONNX detector. Requires numpy + onnxruntime (not installed by default)."""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from ..domain.models import Detection
from ..errors import ModelUnavailableError
from ..services.geometry import nms
from .coco import COCO80


def letterbox(img: Image.Image, size: int = 640):
    w, h = img.size; r = min(size / h, size / w); nw, nh = round(w * r), round(h * r)
    canvas = Image.new("RGB", (size, size), (114, 114, 114)); dw, dh = (size - nw) // 2, (size - nh) // 2
    canvas.paste(img.resize((nw, nh), Image.Resampling.BILINEAR), (dw, dh))
    return canvas, r, (dw, dh)


def decode_yolov8(out, labels: list[str], conf: float, iou_thr: float, ratio: float, pad: tuple[int, int], size_wh: tuple[int, int], model: str) -> list[Detection]:
    """out: array shaped [1, 4+nc, N]. Returns detections in original-image pixels."""
    import numpy as np
    p = np.asarray(out)[0].T; scores = p[:, 4:]; cls = scores.argmax(1); sc = scores[np.arange(len(p)), cls]; m = sc >= conf
    p, cls, sc = p[m], cls[m], sc[m]
    if len(p) == 0:
        return []
    cx, cy, w, h = p[:, 0], p[:, 1], p[:, 2], p[:, 3]
    xyxy = np.stack([cx - w / 2 - pad[0], cy - h / 2 - pad[1], cx + w / 2 - pad[0], cy + h / 2 - pad[1]], 1) / ratio
    W, H = size_wh
    xyxy[:, [0, 2]] = xyxy[:, [0, 2]].clip(0, W); xyxy[:, [1, 3]] = xyxy[:, [1, 3]].clip(0, H)
    dets: list[Detection] = []
    for c in np.unique(cls):
        idx = np.where(cls == c)[0]
        boxes = [tuple(float(v) for v in xyxy[j]) for j in idx]
        for k in nms(boxes, [float(sc[j]) for j in idx], iou_thr):
            dets.append(Detection(labels[int(c)], float(sc[idx[k]]), boxes[k], model))
    return sorted(dets, key=lambda d: -d.confidence)


class OnnxYoloDetector:
    def __init__(self, path: str, labels: list[str] | None = None, conf: float = 0.35, iou_thr: float = 0.5, size: int = 640):
        if not Path(path).is_file():
            raise ModelUnavailableError(f"Detector model file not found: {Path(path).name}")
        try:
            import numpy  # noqa: F401
            import onnxruntime as ort
        except ImportError as exc:
            raise ModelUnavailableError("Detector needs the optional packages numpy and onnxruntime (pip install -r requirements-vision.txt).") from exc
        self.sess = ort.InferenceSession(path, providers=["CPUExecutionProvider"]); self.inp = self.sess.get_inputs()[0].name
        self.labels, self.conf, self.iou_thr, self.size, self.name = labels or COCO80, conf, iou_thr, size, f"onnx:{Path(path).name}"

    def detect(self, img: Image.Image) -> list[Detection]:
        import numpy as np
        lb, r, pad = letterbox(img, self.size)
        x = np.asarray(lb, dtype=np.float32).transpose(2, 0, 1)[None] / 255.0
        return decode_yolov8(self.sess.run(None, {self.inp: np.ascontiguousarray(x)})[0], self.labels, self.conf, self.iou_thr, r, pad, img.size, self.name)


def load_labels(path: str | None) -> list[str] | None:
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else None
