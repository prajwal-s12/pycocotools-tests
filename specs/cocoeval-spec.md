# Spec: what COCOeval computes for boxes (`iouType="bbox"`)

**Status:** draft for M1 (14.12.2026). Rules written from reading `PythonAPI/pycocotools/cocoeval.py`
(fork commit `2971b04`, PyPI 2.0.11) and `common/maskApi.c`. Owner: Samyuktha Suresh.
Drafted with Claude Code; every rule still needs a human read against the code (see "Review" below).

This spec describes the **current behaviour**, quirks included. A test pins what the code does today
and names the rule it checks. Where today's behaviour looks wrong (marked **Quirk**), we test it as it
is and raise it with the maintainer; we do not change `cocoeval.py`.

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
- Dets on images or categories outside these lists are not evaluated.

## Matching one image and category

### R2 Box IoU
- IoU = area of intersection / area of union, computed in `maskApi.c` (`bbIou`).
- Against a **crowd** GT (`iscrowd=1`) the denominator is the det's own area: IoU = intersection / area(det).
  A det lying fully inside a crowd region has IoU 1 with it.

### R3 IoU thresholds
- `T = 10` thresholds: 0.50, 0.55, ..., 0.95 (`np.linspace`). The value printed as 0.90 is stored as
  0.8999999999999999.
- A det can match a GT at threshold `t` if IoU >= `t` (greater **or equal**). The working threshold is
  `min(t, 1 - 1e-10)`.

### R4 Order of detections and ties
- Within an image and category, dets are taken in descending `score`.
- Ties keep their input order (`mergesort` is stable). The same holds when dets of several images are
  pooled in R10: the images come in ascending id order, and a stable sort by score follows.
- **Quirk:** with tied scores, the result depends on the order of the input list (example E3).

### R5 Greedy matching
At each threshold, in the order of R4, each det is matched to at most one GT:
- Candidates are GTs not yet matched at this threshold. A crowd GT stays a candidate after it is matched.
- Among candidates with IoU >= the threshold, the det takes the one with the highest IoU. On equal IoU,
  the later GT in the (ignore-sorted) GT list wins, because the comparison is `<`.
- GTs are sorted so that non-ignored ones come first. Once a det has a non-ignored candidate, it stops
  before reaching ignored GTs: a real GT is preferred over a crowd or out-of-range one.
- A det that matches nothing is unmatched at that threshold.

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
  - GTs outside the range are ignored, like crowd GTs (R6).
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
- So a perfect precision is 1 - 2.2e-16, not exactly 1. Tests must compare with a tolerance.

### R11 101-point interpolated AP
- Precision is first made non-increasing from the right: p[i] = max(p[i:]).
- It is then sampled at `R = 101` recall levels 0.00, 0.01, ..., 1.00. For level r, the sample is the
  precision at the first det whose recall >= r. If recall never reaches r, the sample is 0.
- AP for one (threshold, category, area range, maxDets) is the mean of the 101 samples.
- Example: one TP and nothing else when npig = 2. Recall reaches 0.5, which covers levels 0.00..0.50,
  so AP = 51/101 ≈ 0.505 (E4b, E5).
- Recall for one combination is the recall after the last counted det: 0 if no det counts.

### R12 Missing data
- If a category has no non-ignored GT for an area range (npig = 0), its precision and recall are -1 for
  that range. Averages leave it out. Dets in such a category cost nothing (E9).
- An image-category pair with neither GT nor dets is skipped.
- A det on an image that has no GT of its category is a false positive, if that category has GT
  elsewhere (E8).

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
| rule | read against the code by | date | notes |
|---|---|---|---|
| R1-R15 | _(Samyuktha)_ | | |
| R1-R15 | _(Prajwal, second reader)_ | | |
