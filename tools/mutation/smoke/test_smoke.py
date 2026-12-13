"""Smoke test for the mutation pipeline, not part of the measured test suite.

`make check-kit` runs tools/mutation/run.py with these two tests to show that mutmut reaches
cocoeval.py and can kill mutants. They are the "one test" and "swap" from the M0 Done-when
exercise. Written with Claude Code; see docs/M1.md for the disclosure.
"""

import contextlib
import io

from pycocotools.coco import COCO
from pycocotools.cocoeval import COCOeval
from pytest import approx

GT_BOX = [10, 10, 40, 40]  # x, y, w, h -> area 1600, "medium"
FAR_BOX = [150, 150, 40, 40]  # no overlap with GT_BOX


def bbox_stats(dets):
    gt = COCO()
    gt.dataset = {
        "images": [{"id": 1, "width": 200, "height": 200}],
        "categories": [{"id": 1, "name": "obj"}],
        "annotations": [
            {"id": 1, "image_id": 1, "category_id": 1, "bbox": GT_BOX, "area": 1600, "iscrowd": 0}
        ],
    }
    with contextlib.redirect_stdout(io.StringIO()):
        gt.createIndex()
        dt = gt.loadRes([{"image_id": 1, "category_id": 1, "bbox": b, "score": s} for b, s in dets])
        ev = COCOeval(gt, dt, "bbox")
        ev.evaluate()
        ev.accumulate()
        ev.summarize()
    return ev.stats


def test_exact_match_gives_ap_1():
    """Spec: R2, R9 (example E2a with one detection)."""
    s = bbox_stats([(GT_BOX, 0.9)])
    assert list(s[:3]) == approx([1, 1, 1])  # AP, AP50, AP75
    assert s[4] == approx(1)  # AP medium
    assert s[3] == -1 and s[5] == -1  # no small or large GT


def test_false_positive_ranked_above_hit_halves_ap():
    """Spec: R3, R8 (examples E2a, E2b)."""
    assert bbox_stats([(GT_BOX, 0.9), (FAR_BOX, 0.5)])[0] == approx(1.0)
    above = bbox_stats([(GT_BOX, 0.5), (FAR_BOX, 0.9)])
    assert above[0] == approx(0.5)
    assert above[6] == 0  # AR@1 keeps only the top-scored detection
