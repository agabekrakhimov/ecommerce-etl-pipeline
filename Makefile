# Local workflow for the e-commerce ETL pipeline.

PYTHON ?= python3

.PHONY: install test lint run

install:
	$(PYTHON) -m pip install -r requirements.txt -r requirements-dev.txt

test:
	$(PYTHON) -m pytest tests/ -v

lint:
	$(PYTHON) -m ruff check src tests

run:
	$(PYTHON) src/extract.py
