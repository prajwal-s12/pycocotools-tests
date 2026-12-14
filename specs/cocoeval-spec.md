# Spec: what COCOeval computes for boxes (`iouType="bbox"`)

**Status:** M1 (14.12.2026). Rules written from reading `PythonAPI/pycocotools/cocoeval.py`
(fork commit `2971b04`, PyPI 2.0.11) and `common/maskApi.c`.

This specification covers COCO bounding-box evaluation using the default evaluation parameters unless stated otherwise.

It distinguishes between:

- **Mathematical requirements:** evaluation behaviour that can be independently derived from the metric definitions and
  verified using hand-computed examples.

- **Characterization requirements:** implementation-specific behaviour observed in upstream commit `2971b04`. These rules
  document existing behaviour for regression testing without claiming that every implementation choice is desirable.

R7 and the exceptional call-order behaviour in R15 are characterization requirements. Implementation-specific details
elsewhere are identified explicitly.

When the implementation disagrees with an independently derived expected result, the discrepancy must be investigated
and documented. The agent must not modify the original implementation or silently change the expected result.

Hand-computed examples for these rules are in [cocoeval-examples.md](cocoeval-examples.md).

Notation: a box is `[x, y, w, h]`. "GT" is a ground-truth annotation, "det" a detection.
`T`, `R`, `K`, `A`, `M` are the numbers of IoU thresholds, recall levels, categories, area ranges and
maxDets values.

---

## Inputs

### R1 Inputs and what is evaluated
- GT comes from a `COCO` object, dets from `cocoGt.loadRes(...)`. Each det needs `image_id`,
  `category_id`, `bbox`, `score`; `loadRes` gives it an `id` and sets `area = w * h`.
- For a GT, the `area` **field** decides its area range (R8), not `w * h`.
- Images evaluated: `params.imgIds` (default: all GT images, sorted). Categories: `params.catIds`
  (default: all GT categories, sorted). Duplicate ids are removed (`np.unique`).
- Detections referencing image IDs absent from the COCO ground-truth image list are rejected by `loadRes()`.
- Valid images and categories excluded by the evaluation parameters do not contribute to the default category-aware evaluation.
- Tests use valid bounding boxes with positive width and height and positive, unique annotation IDs within each dataset.
- Empty detection datasets must be constructed separately because the current `loadRes([])` implementation cannot process an empty list.

## Matching one image and category

### R2 Box IoU
- IoU = area of intersection / area of union, computed in `maskApi.c` (`bbIou`).
- Against a **crowd** GT (`iscrowd=1`) the denominator is the det's own area: IoU = intersection / area(det).
  A det lying fully inside a crowd region has IoU 1 with it.

### R3 IoU thresholds

- The default evaluation uses ten IoU thresholds from 0.50 through 0.95 in increments of 0.05.
- A detection meets the IoU requirement when its IoU is at least the working threshold. R5 determines the match.
- Equality is included. An IoU of exactly 0.50 qualifies at threshold 0.50 but does not qualify at threshold 0.55.
- A detection with IoU 0.49 does not qualify at any default threshold.
- For one ordinary ground-truth object and one prediction with IoU exactly 0.50, the expected AP is 0.10, AP50 is 1 and AP75 is 0.
- Implementation detail: the working threshold is capped at `1 - 1e-10`. The R3 characterization test sets the threshold to 1.0 solely to check matching in `evalImgs`. It makes no claim about custom summary statistics (R14).
- Numerical note on the original S1 plan: only 0.50 and 0.75 are exactly representable in binary among these ten thresholds. The R5 overlap 1520/1680 is about 0.90476, less than 0.01 above 0.90. Neither correction changes the expected matches.

### R4 Order of detections and ties
- Within an image and category, dets are taken in descending `score`.
- Ties keep their input order (`mergesort` is stable). The same holds when dets of several images are
  pooled in R10: the images come in ascending id order, and a stable sort by score follows.
- **Quirk:** with tied scores, the result depends on the order of the input list (example E3).

### R5 Greedy matching

At each IoU threshold:

- Detections are processed in descending confidence order.
- Each detection can match at most one ground-truth object.
- Each ordinary ground-truth object can match at most one detection. Crowd ground truths may match multiple detections.
- Eligible non-ignored ground truths take priority over ignored ground truths.
- Among eligible candidates of the same priority, the candidate with the highest IoU is selected.
- If two candidates of the same priority have equal IoU, the later candidate in the stable, ignore-sorted ground-truth list is selected.
- Matching decisions are greedy. Previously assigned detections are not reassigned to maximize the total number of matches.
- Matching is performed independently at every IoU threshold.

### R6 Crowd regions
- A GT with `iscrowd=1` is ignored: it does not count towards recall.
- A det matched to an ignored GT is itself ignored: neither a true nor a false positive.
- One crowd GT can absorb any number of dets (example E4a).

### R7 The `ignore` field of a GT
- For `bbox` and `segm`, a GT's own `ignore` field is overwritten by `iscrowd` (`cocoeval.py` lines 108-109).
  A GT with `ignore=1` and `iscrowd=0` counts as a normal GT.
- **Quirk:** line 108 has no effect. Example E10 pins today's behaviour.

### R8 Area ranges
- Four ranges: `all` [0, 1e10], `small` [0, 32²], `medium` [32², 96²], `large` [96², 1e10].
- Both bounds are inclusive: area 1024 (32²) is small **and** medium; 9216 (96²) is medium and large (E6).
- When evaluating one range:
  - Ground truths outside the selected area range are ignored for scoring. An out-of-range ordinary ground truth retains
    ordinary IoU and one-to-one matching behaviour.
  - Crowd-specific overlap and multiple-matching behaviour
    applies only to ground truths marked `iscrowd=1`.
  - Dets matched to an ignored GT are ignored.
  - **Unmatched** dets outside the range are ignored. Unmatched dets inside the range are false positives.

### R9 Maximum detections per image
- `maxDets = [1, 10, 100]`. For each value, only the top-scored `maxDet` dets of each image and
  category count (order of R4).
- IoUs are computed only for the top 100 dets (`maxDets[-1]`); lower-scored dets never count.

## Accumulating over images

### R10 Precision and recall
For each threshold, category, area range and maxDets value:
- Dets of all evaluated images are pooled and sorted (R4).
- A det is a true positive (TP) if it is matched and not ignored. It is a false positive (FP) if it
  is unmatched and not ignored.
- `npig` is the number of non-ignored GTs over all evaluated images.
- After the k-th det: recall = cumTP / npig, precision = cumTP / (cumTP + cumFP + ε), with
  ε = `np.spacing(1)` ≈ 2.2e-16.
- The implementation adds `np.spacing(1)` to the precision
  denominator. Consequently, a mathematically perfect
  precision may be represented as exactly 1 or a value
  slightly below 1, depending on floating-point rounding.
- Numerical assertions must use an appropriate tolerance,
  such as `pytest.approx`, rather than relying on exact
  floating-point equality.

### R11 101-point interpolated AP
- Precision is first made non-increasing from the right: p[i] = max(p[i:]).
- It is then sampled at `R = 101` recall levels 0.00, 0.01, ..., 1.00. For level r, the sample is the
  precision at the first det whose recall >= r. If recall never reaches r, the sample is 0.
- AP for one (threshold, category, area range, maxDets) is the mean of the 101 samples.
- Example: one TP and nothing else when npig = 2. Recall reaches 0.5, which covers levels 0.00..0.50,
  so AP = 51/101 ≈ 0.505 (E4b, E5).
- Recall for one combination is the recall after the last counted det: 0 if no det counts.

### R12 Missing data

- If no eligible ground-truth object exists for a category
  and area range across all evaluated images, precision and
  recall remain -1 and are excluded from averages.
- If eligible ground truths exist but there are no counted
  detections, precision and recall are zero.
- An image-category pair containing neither ground truths
  nor detections is skipped before area filtering.
- A non-ignored detection on an image with no ground truth
  of its category contributes a false positive when eligible
  ground truths for that category exist elsewhere in the
  evaluated dataset.
- An unmatched detection outside the selected area range
  is ignored according to R8.

## Summary numbers

### R13 The twelve stats
`summarize()` fills `stats` with:

| index | name | IoU | area | maxDets |
|---|---|---|---|---|
| 0 | AP | .50:.95 | all | 100 |
| 1 | AP50 | .50 | all | 100 |
| 2 | AP75 | .75 | all | 100 |
| 3 | AP small | .50:.95 | small | 100 |
| 4 | AP medium | .50:.95 | medium | 100 |
| 5 | AP large | .50:.95 | large | 100 |
| 6 | AR@1 | .50:.95 | all | 1 |
| 7 | AR@10 | .50:.95 | all | 10 |
| 8 | AR@100 | .50:.95 | all | 100 |
| 9 | AR small | .50:.95 | small | 100 |
| 10 | AR medium | .50:.95 | medium | 100 |
| 11 | AR large | .50:.95 | large | 100 |

- An AP stat is the mean of the R11 values over the selected thresholds and categories, leaving out
  -1 entries. An AR stat is the mean of the R11 recalls, in the same way.
- If every selected entry is -1, the stat is -1.

### R14 Parameters
- `iouType` must be `segm`, `bbox` or `keypoints`; anything else raises `Exception`.
- For `bbox` and `segm` the defaults are the values in R3, R8, R9 and R11, with `useCats = 1`.
- With `useCats = 0`, all categories are pooled into one: a det may match a GT of another category.
- The deprecated `useSegm`: if it is not `None`, then 1 means `segm` and any other value means `bbox`.
- Omitting `iouType` uses the constructor default `segm`.
- Explicitly passing `None` or an empty string prints a
  warning and subsequently raises an exception.
- The twelve summary statistics in R13 assume the default
  detection limits, area labels and evaluation configuration.
- Arbitrary custom summary configurations are outside the
  scope of feature 1 unless explicitly specified.

### R15 Call order
- `summarize()` before `accumulate()` raises `Exception('Please run accumulate() first')`.
- `accumulate()` before `evaluate()` prints "Please run evaluate() first" and then raises
  `AttributeError` (`_paramsEval` is still the empty dict from `__init__`).
  **Quirk:** a warning followed by a crash; an explicit error would be clearer.

---

## Out of scope for feature 1
- Segmentation masks (`segm`), keypoints (`computeOks`, `setKpParams`, the keypoint summary) and `coco.py`.
- The text that `summarize()` prints. We test the numbers in `stats`, not the printout.

## Review
See [the worked examples](cocoeval-examples.md#independent-verification) for the review of E1–E14.
