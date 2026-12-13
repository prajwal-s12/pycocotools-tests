"""R2: box IoU is intersection / union; against a crowd GT the denominator is the det's own area.

Conventions (see tests/conftest.py): one image, one category, ids follow list order from 1.
Thresholds t0..t9 = 0.50, 0.55, ..., 0.95 (R3). With one ordinary GT and one det that matches at the
first n thresholds, a matched threshold has AP 1 and recall 1 and an unmatched one has AP 0 and recall 0
(R10, R11, example E12), so AP = n/10 and AR100 = n/10.
"""

import numpy as np
import pytest

T = 10  # number of default IoU thresholds
G = [10, 10, 40, 40]  # ordinary GT, area 40 * 40 = 1600


@pytest.mark.parametrize(
    ("det", "n"),
    [
        # Det inside G (example E1): inter = 40 * 28.8 = 1152, union = 1600 + 1152 - 1152 = 1600,
        # IoU = 0.72 -> eligible at t0..t4 (0.50..0.70) -> n = 5.
        # (inter / det area would give 1.0 -> n = 10.)
        pytest.param([10, 10, 40, 28.8], 5, id="det-inside-gt"),
        # Det encloses G: inter = 1600, union = 2500 + 1600 - 1600 = 2500, IoU = 0.64
        # -> eligible at t0..t2 (0.50..0.60) -> n = 3.
        # (inter / GT area would give 1.0 -> n = 10.)
        pytest.param([5, 5, 50, 50], 3, id="det-encloses-gt"),
        # Offset in x and y: x overlap min(54, 50) - max(14, 10) = 36,
        # y overlap min(58, 50) - max(18, 10) = 32, inter = 36 * 32 = 1152,
        # union = 1600 + 1600 - 1152 = 2048, IoU = 0.5625 -> eligible at t0, t1 -> n = 2.
        # (inter / det area would give 0.72 -> n = 5.)
        pytest.param([14, 18, 40, 40], 2, id="offset-both-axes"),
    ],
)
def test_iou_is_intersection_over_union(bbox_eval, det, n):
    """IoU of a det with an ordinary GT is intersection over union.

    Spec: R2
    """
    res = bbox_eval([G], [(det, 0.9)])
    s = res.stats
    assert s["AP"] == pytest.approx(n / T)
    assert s["AP50"] == pytest.approx(1.0)  # n >= 1 in every case
    assert s["AP75"] == pytest.approx(0.0)  # t5 = 0.75 needs n >= 6
    assert s["AR100"] == pytest.approx(n / T)
    # dtMatches (T x 1): GT id 1 at the first n thresholds, 0 (unmatched) above.
    np.testing.assert_array_equal(res.record()["dtMatches"], [[1]] * n + [[0]] * (T - n))


def test_crowd_iou_uses_detection_area_as_denominator(bbox_eval):
    """Against a crowd GT, IoU = intersection / area(det).

    Spec: R2
    """
    crowd = {"bbox": [0, 0, 40, 40], "iscrowd": 1}  # GT id 1, area 1600
    a = [100, 100, 40, 40]  # GT id 2, ordinary, far from the crowd and from det 1
    half_in = [20, 0, 40, 40]  # det id 1: half of it lies inside the crowd
    # inter(det 1, crowd) = (40 - 20) * 40 = 800, area(det 1) = 1600.
    # Crowd IoU = 800 / 1600 = 0.50 exactly. (Union formula: 800 / (1600 + 1600 - 800) = 1/3.)
    res = bbox_eval([crowd, a], [(half_in, 0.9), (a, 0.8)])

    rec = res.record()
    # GTs are ignore-sorted: [A (id 2), crowd (id 1)]. Dets in score order: [det 1, det 2].
    # t0 = 0.50: det 1 matches the crowd (0.50 >= 0.50); det 2 matches A at every threshold.
    # t1..t9: det 1 has crowd IoU 0.50 < t and IoU 0 with A -> unmatched.
    np.testing.assert_array_equal(rec["dtMatches"], [[1, 2]] + [[0, 2]] * 9)
    # A det matched to the crowd (an ignored GT) is ignored (R6); unmatched det 1 is not.
    np.testing.assert_array_equal(rec["dtIgnore"], [[1, 0]] + [[0, 0]] * 9)

    # npig = 1 (A). Per threshold (R10, R11):
    #   t0: det 1 ignored, det 2 TP -> recall 1, precision 1 at every level -> AP_t = 1.
    #   t1..t9: det 1 FP (score 0.9) before det 2 TP -> recall [0, 1], precision [0, 0.5],
    #           envelope [0.5, 0.5] -> all 101 levels 0.5 -> AP_t = 0.5, recall 1.
    s = res.stats
    assert s["AP"] == pytest.approx((1 + 9 * 0.5) / T)  # 0.55; union formula would give 0.5
    assert s["AP50"] == pytest.approx(1.0)  # union formula would give 0.5
    assert s["AP75"] == pytest.approx(0.5)
    assert s["AR100"] == pytest.approx(1.0)
