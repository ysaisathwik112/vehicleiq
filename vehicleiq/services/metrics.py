"""Detection metrics computed from real predictions vs. ground truth (precision, recall, F1, AP/mAP)."""
from __future__ import annotations

from collections import defaultdict

from .geometry import Box, iou


def _ap(rec: list[float], pre: list[float]) -> float:
    mrec, mpre = [0.0] + rec + [1.0], [0.0] + pre + [0.0]
    for i in range(len(mpre) - 2, -1, -1):
        mpre[i] = max(mpre[i], mpre[i + 1])
    return sum((mrec[i + 1] - mrec[i]) * mpre[i + 1] for i in range(len(mrec) - 1))


def evaluate(preds: list[list[tuple[str, float, Box]]], gts: list[list[tuple[str, Box]]], iou_thr: float = 0.5) -> dict:
    if len(preds) != len(gts):
        raise ValueError("predictions and ground_truth must cover the same images")
    classes = {g[0] for im in gts for g in im} | {p[0] for im in preds for p in im}
    per_class: dict[str, float | None] = {}
    tp_all = fp_all = n_gt_all = 0
    for c in sorted(classes):
        recs = sorted(((conf, i, box) for i, im in enumerate(preds) for (lab, conf, box) in im if lab == c), key=lambda r: -r[0])
        gt_by: dict[int, list[Box]] = defaultdict(list)
        for i, im in enumerate(gts):
            gt_by[i] += [b for (lab, b) in im if lab == c]
        used = {i: [False] * len(v) for i, v in gt_by.items()}
        n_gt = sum(len(v) for v in gt_by.values()); tp = fp = 0; rl: list[float] = []; pl: list[float] = []
        for _conf, i, box in recs:
            best, bj = 0.0, -1
            for j, g in enumerate(gt_by.get(i, [])):
                v = iou(box, g)
                if v > best:
                    best, bj = v, j
            if bj >= 0 and best >= iou_thr and not used[i][bj]:
                used[i][bj] = True; tp += 1
            else:
                fp += 1
            rl.append(tp / n_gt if n_gt else 0.0); pl.append(tp / (tp + fp))
        per_class[c] = round(_ap(rl, pl), 4) if n_gt else None
        tp_all += tp; fp_all += fp; n_gt_all += n_gt
    p = tp_all / (tp_all + fp_all) if tp_all + fp_all else 0.0
    r = tp_all / n_gt_all if n_gt_all else 0.0
    aps = [v for v in per_class.values() if v is not None]
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0,
            "map": round(sum(aps) / len(aps), 4) if aps else None, "iou_threshold": iou_thr, "per_class_ap": per_class, "n_ground_truth": n_gt_all}
