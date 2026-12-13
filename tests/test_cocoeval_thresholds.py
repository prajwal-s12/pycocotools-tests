"""R3: ten IoU thresholds 0.50, 0.55, ..., 0.95; a det is eligible when IoU >= threshold.

Conventions (see tests/conftest.py): one image, one category, ids follow list order from 1.
With one ordinary GT and one det that matches at the first n thresholds, a matched threshold has AP 1
and recall 1 and an unmatched one has AP 0 and recall 0 (R10, R11, example E12), so AP = n/10,
AR100 = n/10, AP50 = 1 if n >= 1 and AP75 = 1 if n >= 6 (t5 = 0.75).

The generated thresholds are floats (t8 is 0.8999999999999999), so every IoU used here is at least
0.01 away from every threshold except the deliberate IoU of exactly 0.50 (t0 = 0.5 is exact).
"""

import numpy as np
import pytest
from pycocotools.cocoeval import Params

T = 10  # number of default IoU thresholds
G = [10, 10, 40, 40]  # ordinary GT, area 1600


def test_default_iou_thresholds():
    """Default box evaluation uses ten thresholds from 0.50 through 0.95 in steps of 0.05.

    Spec: R3
    """
    thrs = Params(iouType="bbox").iouThrs
    assert len(thrs) == T
    # t_k = 0.50 + 0.05 * k for k = 0..9
    assert list(thrs) == pytest.approx([0.50 + 0.05 * k for k in range(T)])


def test_iou_exactly_050_qualifies_only_at_050(bbox_eval):
    """IoU exactly 0.50 qualifies at 0.50 (equality included) but not at 0.55 (example E12).

    Spec: R3
    """
    # Det [10, 10, 20, 40] inside G: inter = 20 * 40 = 800, union = 1600 + 800 - 800 = 1600,
    # IoU = 800 / 1600 = 0.50 -> eligible at t0 only -> n = 1.
    res = bbox_eval([G], [([10, 10, 20, 40], 0.9)])
    s = res.stats
    assert s["AP"] == pytest.approx(0.1)  # (1 + 9 * 0) / 10
    assert s["AP50"] == pytest.approx(1.0)
    assert s["AP75"] == pytest.approx(0.0)
    assert s["AR100"] == pytest.approx(0.1)  # recall 1 at t0, 0 at t1..t9
    np.testing.assert_array_equal(res.record()["dtMatches"], [[1]] + [[0]] * 9)


@pytest.mark.parametrize(
    ("h", "n"),
    [
        pytest.param(49, 0, id="iou-0.49"),  # 0.49 < 0.50 = t0: no default threshold
        pytest.param(94, 9, id="iou-0.94"),  # t8 (0.90) <= 0.94 < t9 (0.95)
        pytest.param(96, 10, id="iou-0.96"),  # 0.96 >= 0.95 = t9: all ten
    ],
)
def test_matched_threshold_count_follows_iou(bbox_eval, h, n):
    """A det matches exactly at the thresholds its IoU reaches; 0.49 reaches none.

    Spec: R3
    """
    # GT [0, 0, 100, 100] (area 10000), det [0, 0, 100, h] inside it:
    # inter = 100 * h, union = 10000 + 100 * h - 100 * h = 10000, IoU = h / 100.
    res = bbox_eval([[0, 0, 100, 100]], [([0, 0, 100, h], 0.9)])
    s = res.stats
    # n = 0: the det is a FP at every threshold, npig = 1 -> AP 0 and recall 0 (not -1).
    assert s["AP"] == pytest.approx(n / T)
    assert s["AP50"] == pytest.approx(1.0 if n >= 1 else 0.0)
    assert s["AP75"] == pytest.approx(1.0 if n >= 6 else 0.0)
    assert s["AR100"] == pytest.approx(n / T)
    np.testing.assert_array_equal(res.record()["dtMatches"], [[1]] * n + [[0]] * (T - n))


@pytest.mark.parametrize(
    ("f", "matched_gt"),
    [
        pytest.param(1 - 5e-11, 1, id="iou-above-cap"),  # 1 - 5e-11 >= 1 - 1e-10
        pytest.param(1 - 2e-10, 0, id="iou-below-cap"),  # 1 - 2e-10 <  1 - 1e-10
    ],
)
def test_working_threshold_is_capped_below_one(bbox_eval, f, matched_gt):
    """Characterization: the working threshold is min(t, 1 - 1e-10), observed with iouThrs = [1.0].

    Spec: R3
    """
    # Det [10, 10, 40, 40 * f] inside G: inter = 1600 * f, union = 1600, IoU = f.
    # Working threshold = min(1.0, 1 - 1e-10) = 1 - 1e-10, so IoU 1 - 5e-11 matches GT id 1
    # although it is below the nominal threshold 1.0, and IoU 1 - 2e-10 stays unmatched.
    res = bbox_eval([G], [([10, 10, 40, 40 * f], 0.9)], iou_thrs=[1.0])
    np.testing.assert_array_equal(res.record()["dtMatches"], [[matched_gt]])
