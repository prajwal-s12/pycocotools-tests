# Draft: issue for ppwwyyxx/cocoapi (not posted yet)

M0 feedback, item 4: ask the maintainer what kind of pull request is welcome **before** writing many
tests. Post this from one of our GitHub accounts once we both agree with the text.

---

**Title:** Would you accept unit tests for `cocoeval.py`?

Hi, thanks for maintaining the pycocotools package.

`tests/test_cases.py` covers the mask utilities, but nothing in the repository exercises `COCOeval`.
A change to the matching, area ranges or AP interpolation would currently pass CI. We are two students
at the University of Konstanz. As a course project, we would like to contribute tests for the box
evaluation, using small synthetic datasets built in code: no downloads, well under a second to run.

Before writing many tests, we'd like to ask:

1. Is a PR like this welcome at all?
2. **Style:** CI runs `tests/test_cases.py` directly as a script with `unittest`. Should new tests
   follow that (unittest, runnable as a script), or is pytest fine? Should we add them to the workflow?
3. **Size:** one PR, or several small ones (e.g. matching, area ranges, AP interpolation)?
4. **Today's behaviour:** the tests would pin the current outputs, quirks included. Two things we
   noticed. Would you like separate issues for them?
   - A GT's own `ignore` field is overwritten by `iscrowd` (`cocoeval.py` lines 108-109), so
     `ignore=1` has no effect for bbox/segm.
   - Calling `accumulate()` before `evaluate()` prints a warning, then raises `AttributeError`.

We use an AI coding agent to help write the tests. We review every test against a written spec of
the evaluation, and mutation testing checks that the tests actually catch faults.

Thanks!
