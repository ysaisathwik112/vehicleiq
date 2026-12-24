"""Lightweight multi-object tracker (greedy IoU + constant velocity) and a detect-every-N scheduler."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from ..domain.models import Detection
from .geometry import iou


@dataclass
class Track:
    track_id: int
    label: str
    box: list[float]
    confidence: float
    vel: list[float] = field(default_factory=lambda: [0.0] * 4)
    hits: int = 1
    missed: int = 0


class IoUTracker:
    def __init__(self, iou_thr: float = 0.3, max_missed: int = 5):
        self.iou_thr, self.max_missed = iou_thr, max_missed
        self.tracks: list[Track] = []
        self._next = 1

    def update(self, dets: Sequence[Detection]) -> list[Track]:
        free = list(range(len(dets)))
        for t in self.tracks:
            best, bi = 0.0, -1
            for i in free:
                if dets[i].label == t.label:
                    v = iou(tuple(t.box), dets[i].box)  # type: ignore[arg-type]
                    if v > best:
                        best, bi = v, i
            if bi >= 0 and best >= self.iou_thr:
                nb = list(dets[bi].box)
                t.vel = [n - o for n, o in zip(nb, t.box, strict=True)]
                t.box, t.confidence, t.hits, t.missed = nb, dets[bi].confidence, t.hits + 1, 0
                free.remove(bi)
            else:
                t.missed += 1
        for i in free:
            self.tracks.append(Track(self._next, dets[i].label, list(dets[i].box), dets[i].confidence)); self._next += 1
        self.tracks = [t for t in self.tracks if t.missed <= self.max_missed]
        return list(self.tracks)

    def coast(self) -> list[Track]:
        for t in self.tracks:
            t.box = [b + v for b, v in zip(t.box, t.vel, strict=True)]; t.missed += 1
        self.tracks = [t for t in self.tracks if t.missed <= self.max_missed]
        return list(self.tracks)


class DetectionScheduler:
    """Run the (expensive) detector every N frames; coast the tracker in between."""
    def __init__(self, detect: Callable[[object], list[Detection]], tracker: IoUTracker | None = None, every_n: int = 5):
        self.detect, self.tracker, self.every_n, self.frame, self.detector_calls = detect, tracker or IoUTracker(), max(1, every_n), 0, 0

    def process(self, frame: object) -> list[Track]:
        run = self.frame % self.every_n == 0
        self.frame += 1
        if run:
            self.detector_calls += 1
            return self.tracker.update(self.detect(frame))
        return self.tracker.coast()
