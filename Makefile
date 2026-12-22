# Run the whole project with one command.
#
#   make          show this help
#   make pipeline simulate, load, validate, clean, evaluate, export (Python only, under a minute)
#   make all      the pipeline plus the R report
#   make workday  Day 8: a simulated working day (needs make pipeline first)
#   make practice list the practice days (needs make pipeline first)
#   make test     run the automated tests
#   make clean    delete generated data (databases, incoming files, exports)
#
# If "make" is not installed:  sudo apt-get install -y make

PYTHON ?= python

.PHONY: help all pipeline data load validate promote export evaluate excel report workday practice test clean

help:
	@echo "make pipeline   simulate, load, validate, clean, evaluate and export (Python only)"
	@echo "make all        pipeline + R report"
	@echo "make workday    a simulated working day: corrections arrive, load, check, answer, report"
	@echo "make practice   list the practice days (then: python python/practice.py start day1)"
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

workday:
	$(PYTHON) python/workday_deliveries.py
	$(PYTHON) python/load_inbox.py
	$(PYTHON) python/apply_corrections.py
	$(PYTHON) python/genetic_evaluation.py
	$(PYTHON) python/weekly_report.py

practice:
	$(PYTHON) python/practice.py list

test:
	$(PYTHON) -m pytest

clean:
	rm -rf data/*.duckdb data/incoming data/export data/inbox data/outbox
