VENV ?= .venv
PY   := $(VENV)/bin/python
BASE ?= 2971b0430e0990f119c60c8708ca66d4a5fed5d0

.PHONY: setup build test lint fmt spec-refs spec-s1 spec-all mutation baseline check-tools check-kit done

setup:
	python3 -m venv $(VENV)
	$(PY) -m pip install -q "numpy>=2,<3" "cython>=3.1" "setuptools>=70.1" pytest mutmut ruff
	$(MAKE) build

build:
	cd PythonAPI && ../$(PY) setup.py build_ext --inplace -q && rm -rf build

test:
	$(PY) -m pytest

lint:
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

fmt:
	$(PY) -m ruff check --fix tests/
	$(PY) -m ruff format tests/

spec-refs:
	$(PY) tools/spec_refs.py --scope references

spec-s1:
	$(PY) tools/spec_refs.py --scope s1

spec-all:
	$(PY) tools/spec_refs.py --scope all

mutation:
	$(PY) tools/mutation/run.py --tests tests --label tests

baseline:
	$(PY) tools/mutation/run.py --tests tests/test_cases.py --label baseline

check-tools:
	$(PY) -m pytest tools/agent_hooks/test_hooks.py tools/mutation/test_runner.py

check-kit: check-tools
	$(PY) tools/mutation/run.py --tests tools/mutation/smoke --label smoke

done:
	$(PY) tools/done.py --base $(BASE)

.PHONY: integrity m1

integrity:
	$(PY) tools/done.py --base $(BASE) --integrity-only

m1: check-tools test lint integrity spec-s1
	@echo "PASS: M1 automated slice checks completed."
	@echo "Run make mutation separately to demonstrate fault detection."