"""Shared fixtures for the COCOeval box-evaluation tests (specs/feature-1-bbox-tests.md).

Every dataset is built in memory, as in tools/mutation/smoke/test_smoke.py:
one image (id 1, 200x200), one category (id 1), GT ids and det ids following list order from 1.
Helpers are fixtures, so test modules never import this file.
"""

import contextlib
import io
from dataclasses import dataclass

import numpy as np
import pytest
from pycocotools.coco import COCO
from pycocotools.cocoeval import COCOeval

# Order of COCOeval.stats (spec R13).
STAT_NAMES = ("AP", "AP50", "AP75", "APs", "APm", "APl", "AR1", "AR10", "AR100", "ARs", "ARm", "ARl")


@dataclass
class BoxEval:
    """A COCOeval that has run evaluate(), accumulate() and summarize()."""

    ev: COCOeval

    @property
    def stats(self) -> dict[str, float]:
        return dict(zip(STAT_NAMES, self.ev.stats, strict=True))

    def record(self, area: str = "all", image_id: int = 1, category_id: int = 1) -> dict:
        """The evalImgs entry of one image, category and area range."""
        p = self.ev.params
        area_range = p.areaRng[p.areaRngLbl.index(area)]
        found = [
            e
            for e in self.ev.evalImgs
            if e is not None
            and e["image_id"] == image_id
            and e["category_id"] == category_id
            and e["aRng"] == area_range
        ]
        assert len(found) == 1, f"expected one evalImgs entry, found {len(found)}"
        return found[0]


def _gt_annotation(ann_id: int, spec) -> dict:
    """A GT from a bbox, or from a dict with "bbox" and optional "iscrowd" (0) and "area" (w * h)."""
    if not isinstance(spec, dict):
        spec = {"bbox": spec}
    _, _, w, h = spec["bbox"]
    return {
        "id": ann_id,
        "image_id": 1,
        "category_id": 1,
        "bbox": list(spec["bbox"]),
        "area": spec.get("area", w * h),
        "iscrowd": spec.get("iscrowd", 0),
    }


def _run_bbox_eval(gts, dets, *, iou_thrs=None) -> BoxEval:
    gt = COCO()
    gt.dataset = {
        "images": [{"id": 1, "width": 200, "height": 200}],
        "categories": [{"id": 1, "name": "obj"}],
        "annotations": [_gt_annotation(i, g) for i, g in enumerate(gts, start=1)],
    }
    with contextlib.redirect_stdout(io.StringIO()):
        gt.createIndex()
        dt = gt.loadRes([{"image_id": 1, "category_id": 1, "bbox": list(b), "score": s} for b, s in dets])
        ev = COCOeval(gt, dt, "bbox")
        if iou_thrs is not None:
            ev.params.iouThrs = np.array(iou_thrs, dtype=float)
        ev.evaluate()
        ev.accumulate()
        ev.summarize()
    return BoxEval(ev)


@pytest.fixture
def bbox_eval():
    """run(gts, dets, *, iou_thrs=None) -> BoxEval. dets are (bbox, score) pairs."""
    return _run_bbox_eval
