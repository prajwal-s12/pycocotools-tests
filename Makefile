VENV ?= .venv
PY   := $(VENV)/bin/python
BASE ?= master

.PHONY: setup build test lint fmt spec-refs mutation baseline check-kit done

setup:            ## create .venv, install tools, build the C extension
	python3 -m venv $(VENV)
	$(PY) -m pip install -q "numpy>=2,<3" "cython>=3.1" "setuptools>=70.1" pytest mutmut ruff
	$(MAKE) build

build:            ## compile pycocotools/_mask in place (needs a C compiler)
	cd PythonAPI && ../$(PY) setup.py build_ext --inplace -q && rm -rf build

test:             ## run all tests on the unmodified package (the stop hook calls this)
	$(PY) -m pytest

lint:             ## ruff on our own files only (tests/test_cocoeval*.py, tools/)
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

fmt:              ## auto-fix lint issues and format our own files
	$(PY) -m ruff check --fix .
	$(PY) -m ruff format .

spec-refs:        ## every test names an existing rule of specs/cocoeval-spec.md
	$(PY) tools/spec_refs.py

mutation:         ## mutation score of cocoeval.py for tests/ -> reports/mutation/tests.json
	$(PY) tools/mutation/run.py

baseline:         ## mutation score with upstream's tests only -> reports/mutation/baseline.json
	$(PY) tools/mutation/run.py --label baseline

check-kit:        ## test the hooks and the mutation pipeline themselves
	$(PY) -m pytest tools/agent_hooks/test_hooks.py
	$(PY) tools/mutation/run.py --tests tools/mutation/smoke --label smoke

done:             ## the machine-checkable "Done when" of specs/feature-1-bbox-tests.md
	$(PY) tools/done.py --base $(BASE)
