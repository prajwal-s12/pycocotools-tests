"""R5: greedy matching of detections to ground truths, independently at every IoU threshold.

Conventions (see tests/conftest.py): one image, one category, GT ids and det ids follow list order
from 1. Thresholds t0..t9 = 0.50, 0.55, ..., 0.95 (R3; t8 is the float 0.8999999999999999, so no IoU
used here lies within 0.01 of a threshold). In evalImgs, dtMatches is T x D (GT id per det, dets in
descending score order, 0 = unmatched) and gtMatches is T x G (det id per GT, GTs ignore-sorted).

Where an expected AP needs the precision / recall arithmetic, the steps follow R10 and R11:
recall = cumTP / npig, precision = cumTP / (cumTP + cumFP), envelope from the right, then 101 recall
levels 0.00..1.00, each taking the precision at the first det whose recall reaches it (0 if none does).
"""

import numpy as np
import pytest

T = 10  # number of default IoU thresholds


def test_disjoint_detections_match_one_to_one(bbox_eval):
    """Each det matches at most one GT and each ordinary GT at most one det, in score order.

    Spec: R5
    """
    a, b, c = [0, 0, 40, 40], [50, 0, 40, 40], [0, 50, 40, 40]  # GT ids 1, 2, 3; no overlaps
    # Dets in descending score: B (id 1), A (id 2), C (id 3). Each has IoU 1 with its own GT and 0 with
    # the others, so at every threshold:
    #   det 1: A has IoU 0 -> skip; B has IoU 1 -> match B.
    #   det 2: A has IoU 1 -> match A (B is already taken).
    #   det 3: A and B are already taken -> skip; C has IoU 1 -> match C.
    res = bbox_eval([a, b, c], [(b, 0.9), (a, 0.8), (c, 0.7)])
    rec = res.record()
    np.testing.assert_array_equal(rec["dtMatches"], [[2, 1, 3]] * T)  # GT id of det 1, 2, 3
    np.testing.assert_array_equal(rec["gtMatches"], [[2, 1, 3]] * T)  # det id of GT A, B, C
    # Three TPs, npig = 3: precision 1 at every level -> AP = 1; recall 3/3 = 1.
    assert res.stats["AP"] == pytest.approx(1.0)
    assert res.stats["AR100"] == pytest.approx(1.0)


def test_ordinary_gt_matches_at_most_one_detection(bbox_eval):
    """A second det on an already matched ordinary GT stays unmatched.

    Spec: R5
    """
    g = [10, 10, 40, 40]  # GT id 1
    # Dets id 1 (0.9) and id 2 (0.8), both exactly on g (IoU 1). At every threshold det 1 takes g;
    # for det 2, g is already matched and not a crowd -> no candidate -> unmatched.
    res = bbox_eval([g], [(g, 0.9), (g, 0.8)])
    rec = res.record()
    np.testing.assert_array_equal(rec["dtMatches"], [[1, 0]] * T)
    np.testing.assert_array_equal(rec["gtMatches"], [[1]] * T)
    # TP then FP, npig = 1: recall [1, 1], precision [1, 0.5], envelope [1, 0.5]; every level is first
    # reached at index 0 -> AP = 1. Recall after the last det = 1 (matching g twice would give 2/1 = 2).
    assert res.stats["AP"] == pytest.approx(1.0)
    assert res.stats["AR100"] == pytest.approx(1.0)


def test_crowd_gt_absorbs_multiple_detections(bbox_eval):
    """A crowd GT can match several dets; each has crowd IoU 1 when it lies inside the region.

    Spec: R2, R5
    """
    # Example E4a with the scores reordered: the crowd dets rank above the TP, so a det that the crowd
    # failed to absorb would be a FP ranked before the TP and lower AP. (In E4a as written, the FPs
    # would follow the only TP and AP would be 1 either way.)
    g = [10, 10, 40, 40]  # GT id 1, ordinary
    crowd = {"bbox": [60, 60, 30, 30], "iscrowd": 1}  # GT id 2, area 900
    d1 = [60, 60, 15, 15]  # det id 1, inside the crowd: crowd IoU = 225 / 225 = 1 (union IoU 0.25)
    d2 = [75, 75, 15, 15]  # det id 2, inside the crowd: crowd IoU = 225 / 225 = 1
    res = bbox_eval([g, crowd], [(d1, 0.9), (d2, 0.8), (g, 0.7)])
    rec = res.record()
    # At every threshold (crowd IoU 1 >= 0.95): det 1 -> crowd; det 2 -> crowd again (a matched crowd
    # stays available); det 3 -> g.
    np.testing.assert_array_equal(rec["dtMatches"], [[2, 2, 1]] * T)
    # Dets matched to the crowd (an ignored GT) are ignored (R6).
    np.testing.assert_array_equal(rec["dtIgnore"], [[1, 1, 0]] * T)
    # Counted dets: only det 3 (TP), npig = 1 -> AP = 1, recall 1.
    # (If the crowd took only det 1: det 2 FP before det 3 TP -> precision 0.5 -> AP 0.5.)
    assert res.stats["AP"] == pytest.approx(1.0)
    assert res.stats["AR100"] == pytest.approx(1.0)


def test_non_ignored_gt_takes_priority_over_crowd(bbox_eval):
    """An eligible ordinary GT wins over a crowd GT with higher IoU; GTs are ignore-sorted.

    Spec: R2, R5
    """
    crowd = {"bbox": [0, 0, 100, 100], "iscrowd": 1}  # GT id 1, listed first, area 10000
    a = [10, 10, 40, 40]  # GT id 2, ordinary, area 1600
    det = [10, 10, 40, 25]  # inside A and inside the crowd
    # IoU(det, A) = (40 * 25) / 1600 = 1000 / 1600 = 0.625. Crowd IoU = 1000 / 1000 = 1.
    res = bbox_eval([crowd, a], [(det, 0.9)])
    rec = res.record()
    # Ignore-sorted GT list: ordinary A before the crowd.
    assert rec["gtIds"] == [2, 1]
    np.testing.assert_array_equal(rec["gtIgnore"], [0, 1])
    # t0..t2 (0.50, 0.55, 0.60 <= 0.625): A is eligible -> A, though the crowd's IoU is higher.
    # t3..t9 (0.65..0.95 > 0.625): only the crowd is eligible -> crowd, so the det is ignored (R6).
    np.testing.assert_array_equal(rec["dtMatches"], [[2]] * 3 + [[1]] * 7)
    np.testing.assert_array_equal(rec["dtIgnore"], [[0]] * 3 + [[1]] * 7)
    # npig = 1. t0..t2: one TP -> AP_t 1, recall 1. t3..t9: no counted det -> AP_t 0, recall 0.
    s = res.stats
    assert s["AP"] == pytest.approx(3 / T)
    assert s["AP50"] == pytest.approx(1.0)
    assert s["AP75"] == pytest.approx(0.0)
    assert s["AR100"] == pytest.approx(3 / T)


LOW = [0, 0, 40, 40]
HIGH = [10, 0, 40, 40]
DET = [8, 0, 40, 40]
# IoU(DET, LOW):  x overlap min(48, 40) - max(8, 0) = 32, inter 32 * 40 = 1280,
#                 union 1600 + 1600 - 1280 = 1920 -> 0.667.
# IoU(DET, HIGH): x overlap min(48, 50) - max(8, 10) = 38, inter 38 * 40 = 1520,
#                 union 3200 - 1520 = 1680 -> 0.905.


@pytest.mark.parametrize(
    ("gts", "high_id", "gt_row"),
    [
        pytest.param([LOW, HIGH], 2, [0, 1], id="lower-iou-listed-first"),
        pytest.param([HIGH, LOW], 1, [1, 0], id="higher-iou-listed-first"),
    ],
)
def test_highest_iou_candidate_wins(bbox_eval, gts, high_id, gt_row):
    """Among eligible candidates of the same priority, the highest IoU is selected.

    Spec: R5
    """
    # t0..t3 (0.50..0.65 <= 0.667): both GTs are eligible -> HIGH wins in either list order.
    # t4..t8 (0.70..0.90 <= 0.905): only HIGH is eligible. t9 (0.95): neither.
    res = bbox_eval(gts, [(DET, 0.9)])
    rec = res.record()
    np.testing.assert_array_equal(rec["dtMatches"], [[high_id]] * 9 + [[0]])
    np.testing.assert_array_equal(rec["gtMatches"], [gt_row] * 9 + [[0, 0]])


def test_equal_iou_later_gt_wins(bbox_eval):
    """With equal IoU, the later candidate in the GT list is selected (example E11).

    Spec: R5
    """
    twin = [0, 0, 20, 20]  # GT ids 1 and 2, identical boxes
    res = bbox_eval([twin, twin], [(twin, 0.9)])
    rec = res.record()
    # IoU 1 with both GTs at every threshold; the later equal candidate (id 2) replaces the first.
    np.testing.assert_array_equal(rec["dtMatches"], [[2]] * T)
    np.testing.assert_array_equal(rec["gtMatches"], [[0, 1]] * T)
    # npig = 2, one TP: recall 0.5, precision 1 -> levels 0.00..0.50 (51 of 101) are 1 -> AP 51/101.
    assert res.stats["AP"] == pytest.approx(51 / 101)
    assert res.stats["AR100"] == pytest.approx(0.5)


def test_ignore_sort_is_stable_for_many_gts(bbox_eval):
    """The ignore-sorted GT list is stable, so ties go to the last ordinary GT in input order.

    Spec: R5
    """
    # 20 GTs, ids 1..20: ids divisible by 3 are crowd regions away from the det, the other 14 are
    # identical ordinary boxes. 20 elements: more than an unstable sort keeps in order by accident.
    ordinary = [0, 0, 20, 20]
    crowd = {"bbox": [150, 150, 20, 20], "iscrowd": 1}
    gts = [crowd if i % 3 == 0 else ordinary for i in range(1, 21)]
    res = bbox_eval(gts, [(ordinary, 0.9)])
    rec = res.record()
    ordinary_ids = [i for i in range(1, 21) if i % 3 != 0]  # 1, 2, 4, 5, ..., 19, 20
    crowd_ids = [i for i in range(1, 21) if i % 3 == 0]  # 3, 6, ..., 18
    # Stable sort by ignore flag: ordinary GTs first, each group in input order.
    assert rec["gtIds"] == ordinary_ids + crowd_ids
    # All 14 ordinary GTs have IoU 1; each equal candidate replaces the previous one, so the last
    # ordinary GT (id 20) is selected before the loop reaches the crowd GTs.
    np.testing.assert_array_equal(rec["dtMatches"], [[20]] * T)
    # npig = 14, one TP: recall 1/14 = 0.0714 reaches levels 0.00..0.07 (8 of 101), precision 1
    # -> AP 8/101 at every threshold; AR100 = 1/14.
    assert res.stats["AP"] == pytest.approx(8 / 101)
    assert res.stats["AR100"] == pytest.approx(1 / 14)


GREEDY_A = [0, 0, 40, 40]  # GT id 1
GREEDY_B = [20, 0, 40, 40]  # GT id 2
GREEDY_LO = [0, 0, 40, 37]  # det id 1, score 0.8, listed first
GREEDY_HI = [8, 0, 40, 40]  # det id 2, score 0.9
# IoU(HI, A): x overlap min(48, 40) - max(8, 0) = 32 -> 1280 / (3200 - 1280 = 1920) = 0.667
# IoU(HI, B): x overlap min(48, 60) - max(8, 20) = 28 -> 1120 / (3200 - 1120 = 2080) = 0.538
# IoU(LO, A): LO inside A -> 40 * 37 = 1480 / 1600 = 0.925
# IoU(LO, B): x overlap min(40, 60) - max(0, 20) = 20, y overlap 37 -> 740 / (1600 + 1480 - 740 = 2340)
#             = 0.316


def _greedy_eval(bbox_eval):
    return bbox_eval([GREEDY_A, GREEDY_B], [(GREEDY_LO, 0.8), (GREEDY_HI, 0.9)])


def test_greedy_matching_does_not_reassign(bbox_eval):
    """Dets are matched greedily in score order; an earlier match is never moved to free a GT.

    Spec: R5
    """
    res = _greedy_eval(bbox_eval)
    rec = res.record()
    # Processed in descending score: HI (det id 2) before LO (det id 1), although LO is listed first.
    assert rec["dtIds"] == [2, 1]
    # t0 = 0.50: HI is eligible for A (0.667) and B (0.538) and takes A, the higher IoU.
    # LO then finds A taken and B below the threshold (0.316) -> unmatched. HI is not moved to B,
    # although HI -> B and LO -> A would match both.
    np.testing.assert_array_equal(rec["dtMatches"][0], [1, 0])
    np.testing.assert_array_equal(rec["gtMatches"][0], [2, 0])
    # t0: TP then FP, npig = 2 -> recall [0.5, 0.5], precision [1, 0.5] -> levels 0.00..0.50 are 1
    # -> AP50 = 51/101 (an optimal assignment would give 1).
    assert res.stats["AP50"] == pytest.approx(51 / 101)


def test_matching_is_independent_per_threshold(bbox_eval):
    """A GT taken at a low threshold is free again at a threshold where its first det fails.

    Spec: R5
    """
    res = _greedy_eval(bbox_eval)
    rec = res.record()
    # t0..t3 (0.50..0.65 <= 0.667): HI -> A; LO unmatched (A taken, IoU(LO, B) 0.316).
    # t4..t8 (0.70..0.90): HI misses A (0.667) and B (0.538); A is free, LO -> A (0.925).
    # t9 (0.95): nothing reaches 0.95.
    np.testing.assert_array_equal(rec["dtMatches"], [[1, 0]] * 4 + [[0, 1]] * 5 + [[0, 0]])
    np.testing.assert_array_equal(rec["gtMatches"], [[2, 0]] * 4 + [[1, 0]] * 5 + [[0, 0]])
    # npig = 2. Per threshold, dets in score order HI, LO:
    #   t0..t3: TP, FP -> 51/101 (see the greedy test), recall 0.5.
    #   t4..t8: FP, TP -> recall [0, 0.5], precision [0, 0.5], envelope [0.5, 0.5]
    #           -> levels 0.00..0.50 are 0.5 -> 25.5/101, recall 0.5.
    #   t9: FP, FP -> 0, recall 0.
    s = res.stats
    assert s["AP"] == pytest.approx((4 * 51 / 101 + 5 * 25.5 / 101 + 0) / T)  # 331.5 / 1010
    assert s["AP50"] == pytest.approx(51 / 101)
    assert s["AP75"] == pytest.approx(25.5 / 101)  # t5 = 0.75 is in t4..t8
    assert s["AR100"] == pytest.approx((9 * 0.5 + 0) / T)  # 0.45
