# Hand-computed examples for the COCOeval spec

Each example is small enough to work out on paper from [cocoeval-spec.md](cocoeval-spec.md) alone.
That is the point: the expected values must not come from running the code (M0 feedback, item 2).

**How these were made.** Examples E1–E11 were initially
drafted with Claude Code on 10.12.2026. Examples E12–E14
were added during a subsequent Codex-assisted review.

Expected results are derived from the mathematical rules.
All 17 cases, including the a/b variants, have been
cross-checked against the implementation at commit 2971b04.

Independent human verification is recorded separately
in the review table below.

**Setup used by all examples** unless stated otherwise:
- One image (id 1, 200×200) and one category (id 1).
- GT ids follow list order. Every GT has `iscrowd=0` and `area = w*h` unless stated otherwise.
- Boxes are `[x, y, w, h]`.
- `G = [10, 10, 40, 40]` (area 1600, medium). `FAR = [150, 150, 40, 40]` (medium, no overlap with G).
- Stats use the names of R13. With one category and one image, "mean over categories" is just the one value.

---

### E1. Partial overlap: IoU 0.72 matches at 5 of 10 thresholds (R2, R3, R11, R13)
- **Input:** GT `G`; det `[10, 10, 40, 28.8]`, score 0.9.
- **IoU:** intersection 40 × 28.8 = 1152; union 1600 + 1152 − 1152 = 1600; IoU = 0.72.
- **Thresholds:** IoU ≥ t holds for t = 0.50, 0.55, 0.60, 0.65, 0.70. That is 5 of 10.
- **Matched thresholds:** one TP, recall 1, precision ≈ 1, so all 101 samples are ≈ 1 and AP ≈ 1.
- **Unmatched thresholds:** one FP, recall 0. The sample at r = 0 is precision 0; the rest are 0. AP = 0.
- **Expected:** AP = 5/10 = 0.5, AP50 = 1, AP75 = 0, APm = 0.5, APs = APl = −1 (no small or large GT),
  AR1 = AR10 = AR100 = ARm = 0.5.

### E2. A false positive above or below the hit (R4, R10, R11)
- **E2a.** Dets `G` (0.9) and `FAR` (0.5).
  - Order: TP then FP. Recall [1, 1], precision [1, 0.5]; after the envelope [1, 0.5].
  - Every level r ≤ 1 is first reached at index 0, so all samples are 1.
  - **Expected:** AP = 1, AR1 = 1.
- **E2b.** Dets `G` (0.5) and `FAR` (0.9).
  - Order: FP then TP. Recall [0, 1], precision [0, 0.5]; after the envelope [0.5, 0.5].
  - r = 0 gives index 0 (0.5); r > 0 gives index 1 (0.5).
  - **Expected:** AP = 0.5. AR1 = 0, because maxDet 1 keeps only the FP. AR10 = 1.

### E3. Tied scores follow the input order (R4, quirk)
- **E3a.** Dets `FAR` (0.8) then `G` (0.8), in that order. Same as E2b. **Expected:** AP = 0.5.
- **E3b.** Dets `G` (0.8) then `FAR` (0.8). Same as E2a. **Expected:** AP = 1.

### E4. Crowd region (R2, R5, R6, R8, R11)
- **Input:**
  - GT 1 = `G`. GT 2 = `[60, 60, 30, 30]`, area 900, `iscrowd=1`.
  - Dets: `G` (0.9), `[60, 60, 15, 15]` (0.8), `[75, 75, 15, 15]` (0.7).
- **E4a (crowd):**
  - Both small dets lie inside the crowd box: IoU = 225 / 225 = 1 by the crowd rule.
  - Det 1 matches GT 1. Det 2 and det 3 both match the crowd GT and are ignored.
  - npig = 1 and there is one TP.
  - **Expected:** AP = 1, AR100 = 1.
  - Small range: GT 1 is outside it and GT 2 is a crowd, so npig = 0 and APs = −1.
  - Medium range: GT 1 is counted, and det 2 and det 3 are matched to an ignored GT. APm = 1.
- **E4b (same boxes, GT 2 with `iscrowd=0`):**
  - IoU of det 2 with GT 2 = 225 / 900 = 0.25 < 0.5, so det 2 and det 3 are FPs.
  - npig = 2, order TP, FP, FP. Recall [0.5, 0.5, 0.5] reaches levels 0.00..0.50 only.
  - **Expected:** AP = 51/101 ≈ 0.50495, AR100 = 0.5.

### E5. Area ranges (R8, R11, R12)
- **Input:** GT 1 = `[5, 5, 20, 20]` (area 400, small); GT 2 = `[0, 30, 100, 100]` (area 10000, large).
  Det `[5, 5, 20, 20]`, score 0.9.
- **all:** npig = 2 and one TP. AP = 51/101 ≈ 0.50495, AR100 = 0.5.
- **small:** GT 2 is ignored, so npig = 1 and one TP. APs = 1, ARs = 1.
- **medium:** both GTs are outside the range, so npig = 0. APm = −1, ARm = −1.
- **large:**
  - GT 1 is ignored, and the det matches it, so the det is ignored.
  - npig = 1 (GT 2) and no TP. Recall 0, all samples 0.
  - APl = 0, ARl = 0.

### E6. Area exactly 32² is small and medium (R8)
- **Input:** GT `[0, 0, 32, 32]` (area 1024); det the same box, score 0.9.
- **Expected:** APs = 1, APm = 1, APl = −1.

### E7. maxDets (R9, R13)
- **Input:** GTs `[0, 0, 40, 40]`, `[50, 0, 40, 40]`, `[0, 50, 40, 40]`.
  Dets on the same three boxes with scores 0.9, 0.8, 0.7.
- With maxDet 1, only the 0.9 det counts: recall 1/3. With maxDet 10 or 100, all three count.
- **Expected:** AP = 1, AR1 = 1/3, AR10 = 1, AR100 = 1.

### E8. A det on an image without GT is a false positive (R12)
- **Input:** images 1 and 2. GT `G` on image 1.
  Dets: `G` on image 1 (0.5) and `G` on image 2 (0.9).
- Pooled order: the image 2 det (FP, 0.9) comes first, then the image 1 det (TP, 0.5). Same as E2b.
- **Expected:** AP = 0.5, AR100 = 1.

### E9. A category without GT is left out (R12)
- **Input:** categories 1 and 2; GT `G` in category 1.
  Dets: `G` in category 1 (0.9) and `FAR` in category 2 (0.95).
- Category 2 has npig = 0, so its values are −1 and left out. Category 1 has AP 1.
- **Expected:** AP = 1, AR100 = 1. Not 0.5: the category 2 det costs nothing.

### E10. The `ignore` field is overwritten (R7, quirk)
- **Input:** GT `G` with `ignore=1`, `iscrowd=0`; det `G`, score 0.9.
- **Expected:** AP = 1.
  - If the `ignore` field were honoured, npig would be 0 and AP would be −1.

### E11. Equal IoU with two GTs: the later GT wins (R5)
- **Input:** two GTs, both `[0, 0, 20, 20]` (ids 1 and 2); det `[0, 0, 20, 20]`, score 0.9.
- Both GTs have IoU 1. The comparison is `<`, so the second, equal candidate replaces the first.
- **Expected:** at every threshold the det is matched to GT id 2 (`dtMatches` in `evalImgs`).
- Only one of the two GTs is found: npig = 2, recall 0.5, which reaches levels 0.00..0.50.
  AP = 51/101 ≈ 0.50495, AR100 = 0.5.

### E12. Exact IoU threshold (R2, R3)

- GT: [10, 10, 40, 40].
- Detection: [10, 10, 20, 40], confidence 0.9.
- Intersection = 20 × 40 = 800.
- Union = 1600.
- IoU = 800 / 1600 = 0.50.
- Exactly one of ten thresholds qualifies.
- Expected: AP = 0.10, AP50 = 1, AP75 = 0,
  AR100 = 0.10.

### E13. Precision interpolation (R4, R10, R11)

- GT1: [10, 10, 40, 40].
- GT2: [100, 100, 40, 40].
- Detections:
  - GT1, confidence 0.95.
  - [150, 150, 40, 40], confidence 0.90.
  - GT2, confidence 0.80.
- Ranked outcomes: TP, FP, TP.
- Cumulative TP: [1, 1, 2].
- Cumulative FP: [0, 1, 1].
- Recall: [0.5, 0.5, 1].
- Precision: [1, 0.5, 2/3].
- Interpolated precision: [1, 2/3, 2/3].
- Expected AP = (51 × 1 + 50 × 2/3) / 101
  ≈ 0.83498.
- Expected AR1 = 0.5, AR10 = AR100 = 1.

### E14. Ground truth without predictions (R12, R13)

- One image and one category.
- GT: [10, 10, 40, 40].
- No detections.
- Construct an empty COCO detection dataset with matching
  image and category metadata and an empty annotations list.
- Eligible ground-truth count = 1.
- True positives = 0.
- Expected: AP = AP50 = AP75 = APm = 0.
- Expected: AR1 = AR10 = AR100 = ARm = 0.
- Expected: APs = APl = ARs = ARl = -1.

---

| Example | Independently verified by | Date | Agrees? |
|---|---|---|---|
| E1 | | | |
| E2a, E2b | | | |
| E3a, E3b | | | |
| E4a, E4b | | | |
| E5 | | | |
| E6 | | | |
| E7 | | | |
| E8 | | | |
| E9 | | | |
| E10 | | | |
| E11 | | | |
| E12 | | | |
| E13 | | | |
| E14 | | | |
