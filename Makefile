.PHONY: test compile harvest build promote site audit links preflight clean-pyc
PYTHON ?= python3

test:
	$(PYTHON) -m unittest discover -s tests -v

compile:
	$(PYTHON) -m compileall -q *.py tests/*.py

preflight:
	$(PYTHON) preflight.py

harvest:
	$(PYTHON) phase2_harvest.py

build:
	$(PYTHON) phase2_harvest.py && $(PYTHON) build_phase2.py && $(PYTHON) promote_release.py

site:
	$(PYTHON) build_site.py

audit:
	$(PYTHON) audit_coverage.py --categories-dir output/categories --out output/COVERAGE_AUDIT.md

links:
	$(PYTHON) link_checker.py --workers 24 --timeout 15

clean-pyc:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
