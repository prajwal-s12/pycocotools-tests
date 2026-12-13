# S1 test plan: box IoU, IoU thresholds, greedy matching (R2, R3, R5)

Approved by the human on 2026-12-13. Decisions taken during planning:
- Include the R3 cap characterization test (custom `iouThrs=[1.0]`) as a separate R3 test.
- Include the ≥17-GT stable ignore-sort test (R5).
- Run `make mutation` once as part of verification.

## Context
`PythonAPI/pycocotools/cocoeval.py` has no tests. The smoke tests (one GT) leave many matching-loop mutants
alive: 70 in `evaluateImg` and 29 in `computeIoU`. Each S1 test checks one bullet of R2, R3 or R5 in
`specs/cocoeval-spec.md`, aimed where possible at a surviving mutant. Expected values are derived by hand.
S1 acceptance: `make m1` green, hand-checked values, and `make mutation` showing at least one relevant mutant killed.

## Files
- `tests/conftest.py`: fixtures
- `tests/test_cocoeval_iou.py`: R2
- `tests/test_cocoeval_thresholds.py`: R3
- `tests/test_cocoeval_matching.py`: R5
- `PLAN.md`: this file

## Fixtures (`tests/conftest.py`)
- Build datasets the way `tools/mutation/smoke/test_smoke.py` does, with stdout redirected.
- Helpers are fixtures, because the mutation runner copies `tests/` to its own workspace.
- `bbox_eval` returns `run(gts, dets, *, iou_thrs=None)`:
  - It runs evaluate, accumulate and summarize.
  - It returns `.ev`, `.stats` (a dict keyed by name) and `.record(area="all")`, the `evalImgs` entry for image 1 and category 1.
  - GTs are given as a bbox or a dict with `bbox`, `iscrowd` (default 0) and `area` (default w·h). Ids follow list order from 1.
  - Dets are given as `(bbox, score)`. `loadRes` assigns ids from 1 in list order.

Notation: t0..t9 = 0.50 … 0.95. A det matching at the first n thresholds of one GT gives:
- AP = n/10
- AP50 = [n≥1]
- AP75 = [n≥6]
- AR100 = n/10

Float constraint: `np.linspace` gives t8 = 0.8999999999999999. Only t0 = 0.5 and t9 = 0.95 are exact.
All IoUs below stay at least 0.01 away from every threshold, except the deliberate 0.50 cases.

## R2: Box IoU
1. `test_iou_is_intersection_over_union`: parametrized. GT `G = [10,10,40,40]`, det at 0.9.

   | Case | Det | ∩/∪ | IoU | n | AP |
   |---|---|---|---|---|---|
   | Inside (E1) | `[10,10,40,28.8]` | 1152/1600 | 0.72 | 5 | 0.5 |
   | Encloses | `[5,5,50,50]` | 1600/2500 | 0.64 | 3 | 0.3 |
   | Offset x and y | `[14,18,40,40]` | 1152/2048 | 0.5625 | 2 | 0.2 |

2. `test_crowd_iou_uses_detection_area_as_denominator`
   - GTs: crowd `C = [0,0,40,40]` (id 1) and ordinary `A = [100,100,40,40]` (id 2).
   - Dets: `[20,0,40,40]` at 0.9 and `A` at 0.8.
   - Crowd IoU = 800/1600 = 0.50.
   - t0: det 1 is ignored. t1–t9: det 1 is an FP above the TP, giving AP_t = 0.5.
   - AP = 0.55, AP50 = 1, AP75 = 0.5, AR100 = 1.

## R3: IoU thresholds
3. `test_default_iou_thresholds`: there are 10 thresholds, ≈ [0.50 … 0.95].
4. `test_iou_exactly_050_qualifies_only_at_050` (E12): AP = 0.1, AP50 = 1, AP75 = 0, AR100 = 0.1.
5. `test_matched_threshold_count_follows_iou`: det `[0,0,100,h]` in GT `[0,0,100,100]`.
   - h = 49 → n = 0
   - h = 94 → n = 9
   - h = 96 → n = 10
6. `test_working_threshold_is_capped_below_one`: `iouThrs = [1.0]`.
   - IoU 1−5e-11 matches.
   - IoU 1−2e-10 does not match. The cap is 1−1e-10.

## R5: Greedy matching
7. `test_disjoint_detections_match_one_to_one`: dets B, A, C. Every `dtMatches` row and every `gtMatches` row = [2,1,3]. AP = 1.
8. `test_ordinary_gt_matches_at_most_one_detection`: `dtMatches` = [1,0], `gtMatches` = [1]. AP = 1, AR100 = 1.
9. `test_crowd_gt_absorbs_multiple_detections` (E4a with scores reordered): `dtMatches` = [2,2,1], `dtIgnore` = [1,1,0]. AP = 1.
10. `test_non_ignored_gt_takes_priority_over_crowd`
    - `gtIds` = [2,1]
    - t0–t2 → A
    - t3–t9 → crowd (ignored)
    - AP = 0.3
11. `test_highest_iou_candidate_wins`: IoU 0.667 vs 0.905. `high` wins in rows 0–8 for both GT orders.
12. `test_equal_iou_later_gt_wins` (E11): `dtMatches` = [2], `gtMatches` = [0,1], AP = 51/101.
13. `test_ignore_sort_is_stable_for_many_gts`: 20 GTs. `gtIds` are stable with ignored GTs last. The det matches id 20. AP = 8/101, AR100 = 1/14.
14. `test_greedy_matching_does_not_reassign` and 15. `test_matching_is_independent_per_threshold`
    - GTs A, B. Dets `lo` (0.8, id 1) and `hi` (0.9, id 2).
    - IoUs: hi/A 0.667, hi/B 0.538, lo/A 0.925, lo/B 0.316.
    - `dtMatches`: rows 0–3 [1,0], rows 4–8 [0,1], row 9 [0,0].
    - AP = 331.5/1010, AP50 = 51/101, AP75 = 25.5/101, AR100 = 0.45.

## Mutant targets (to be confirmed by `make mutation`)
| `evaluateImg` mutants | Test |
|---|---|
| 91, 92, 113, 116 | 8 |
| 93, 105, 106 | 7 |
| 94 | 9 and 10 |
| 95, 101 | 11 |
| 58, 61, 97, 99, 100, 102, 103 | 10 |
| 104 | 4 and 12 |
| 82, 83 | 6 |
| 33, 35 | 13 |

Proposed equivalents, for humans to decide:
- `evaluateImg` 96 and 98
- `evaluateImg` 39 and `computeIoU` 20 (`'MERGESORT'`)
- `setDetParams` 11 (`endpoint=True` is numpy's default)

## Ambiguities
1. t8 = 0.8999999999999999. The spec says only "may differ".
2. E4a's score order cannot distinguish single from multiple crowd absorption.
3. For a crowd GT, `gtMatches` keeps only the last det id. This is unspecified and not asserted.
4. Test 6 uses custom thresholds, which sits in tension with R14. It was approved as R3 characterization.
5. The smoke-test docstrings cite unrelated rules.

## Verification
1. Run `make test`, `make spec-refs`, `make lint`, `make spec-s1` and `make m1`.
2. Time a full pytest run; it must take under 10 s.
3. Run `make mutation` once.
4. Run `git status` to check that only allowed files changed.
