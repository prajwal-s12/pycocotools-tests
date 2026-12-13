# Specification — Testing COCOeval with AI coding agents

**Authors:** Prajwal Manjunath and Samyuktha Suresh  
**Upstream:** ppwwyyxx/cocoapi, commit `2971b04`

## 1. Objective

Develop a regression test suite for bounding-box evaluation in
`pycocotools.cocoeval.COCOeval` using AI coding agents.

The suite should detect changes that silently alter object detection
metrics. We measure its effectiveness through mutation testing.

Expected results are derived from the mathematical specification
and hand-calculated examples. Existing implementation quirks are
documented and tested explicitly.

## 2. Acceptance criteria

| Criterion | Verification | Target |
|---|---|---|
| Correctness | `make test` | All tests pass |
| Mutation effectiveness | `make mutation` | At least 90% in scope |
| Source integrity | `make integrity` | Zero protected files changed |
| Rule coverage | `make spec-all` | All 15 rules referenced |
| Traceability | `make spec-refs` | Zero invalid or missing references |
| Code quality | `make lint` | Exit code 0 |
| Test runtime | Timed pytest run | Under 10 seconds |

Tests use small synthetic datasets constructed in memory, require
no network access and introduce no additional test dependencies.

Mutation score = killed mutants / (in-scope mutants − equivalent mutants).

Both team members must agree on each equivalent-mutant exclusion
and record its justification. Raw mutant counts are retained.
Remaining survivors are reviewed for missing tests or specification gaps.

## 3. Edge cases and expected behaviour

Unless stated otherwise, examples use one category and default
evaluation parameters. GT means ground truth.

- **Exact threshold (E12).** A 20×40 detection inside a 40×40 GT
  has IoU 0.50. AP50 = 1, AP75 = 0 and AP = 0.10.
- **Equal overlap (E11).** One detection overlaps two identical
  ordinary GTs equally. The later GT is matched. AP = 51/101.
- **Tied confidence (E3).** A false positive preceding a correct
  detection with the same score gives AP = 0.5. Reversing their
  order gives AP = 1.
- **Crowd regions (E4a).** Two detections inside the same crowd
  region are ignored. With one separate perfect ordinary match,
  AP = 1.
- **Area boundary (E6).** A perfectly detected 32×32 object
  contributes to both small and medium ranges. APs = APm = 1.
- **Detection limit (E7).** Three distinct GTs with three perfect
  detections give AR1 = 1/3 and AR10 = 1.
- **Missing predictions (E14).** One eligible GT and no detections
  give AP = 0 and AR100 = 0.

## 4. Development slices

| Slice | Rules      | Deliverable |
|-------|------------|-------------|
| S1    | R2, R3, R5 | IoU, threshold boundaries and greedy matching |
| S2    | R1, R4, R9 | Input selection, score ordering and detection limits |
| S3    | R6, R7, R8 | Crowd handling, ignore flags and area ranges |
| S4    | R10,R11,R12| Precision, recall, interpolated AP and missing data |
| S5    | R13,R14,R15| Summary statistics, parameters and call order |

M1 covers S1. Its acceptance requires `make m1` to pass,
hand-checked expected values and evidence that the generated
tests detect at least one relevant mutation.

M2 covers the remaining slices and surviving-mutant analysis.

## 5. Out of scope

- Segmentation and keypoint evaluation.
- Changes to production code or fixes to existing behaviour.
- Testing the C implementation independently.
- Printed summary formatting and performance optimisation.
- Training detection models or downloading the COCO dataset.

## 6. Detailed specifications

- [Behavioural rules](specs/cocoeval-spec.md)
- [Worked examples](specs/cocoeval-examples.md)
- [Test implementation constraints](specs/feature-1-bbox-tests.md)
