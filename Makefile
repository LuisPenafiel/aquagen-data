# Run the whole project with one command.
#
#   make          show this help
#   make pipeline simulate, load, validate, clean, evaluate, export (Python only, under a minute)
#   make all      the pipeline plus the R report
#   make test     run the automated tests
#   make clean    delete generated data (databases, incoming files, exports)
#
# If "make" is not installed:  sudo apt-get install -y make

PYTHON ?= python

.PHONY: help all pipeline data load validate promote export evaluate excel report test clean

help:
	@echo "make pipeline   simulate, load, validate, clean, evaluate and export (Python only)"
	@echo "make all        pipeline + R report"
	@echo "make test       run the tests"
	@echo "make clean      delete generated data"
	@echo "single steps:   data load validate promote export evaluate excel report"

all: pipeline report

pipeline: data load validate promote export evaluate excel

data:
	$(PYTHON) python/simulate_data.py
	$(PYTHON) python/make_incoming_files.py

load:
	$(PYTHON) python/load_staging.py

validate:
	$(PYTHON) python/validate.py

promote:
	$(PYTHON) python/promote.py

export:
	$(PYTHON) python/export_for_r.py
	$(PYTHON) python/export_for_evaluation.py

evaluate:
	$(PYTHON) python/genetic_evaluation.py

excel:
	$(PYTHON) python/export_excel.py

report:
	Rscript r/render_report.R

test:
	$(PYTHON) -m pytest

clean:
	rm -rf data/*.duckdb data/incoming data/export
