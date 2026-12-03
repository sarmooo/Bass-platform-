.PHONY: demo test lint typecheck cov help

help:
	@echo "make demo        - run all behavior demos (offline, SQLite)"
	@echo "make demo-chaos  - run one demo (durable|chaos|ratelimit|cron|reliability)"
	@echo "make test        - run the test suite"
	@echo "make lint        - ruff"
	@echo "make typecheck   - mypy"
	@echo "make cov         - tests with coverage gate"

# Reproducible live demos of the platform's behaviors:
#   make demo            (all)
#   make demo-chaos      (durable | chaos | ratelimit | cron | reliability)
demo:
	cd reference && python -m scripts.demos

demo-%:
	cd reference && python -m scripts.demos $*

test:
	cd reference && python -m pytest -q

lint:
	cd reference && ruff check bass tests

typecheck:
	cd reference && mypy bass

cov:
	cd reference && python -m pytest -q --cov=bass --cov-report=term-missing --cov-fail-under=80
