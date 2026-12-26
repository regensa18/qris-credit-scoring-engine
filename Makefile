VENV ?= venv
PYTHON ?= python3
PORT ?= 8000
BIN := $(VENV)/bin

.PHONY: install api test

install: ## create the venv and install runtime + dev dependencies (TD-019)
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install -r requirements-dev.txt

api: ## run the HTTP API with auto-reload (http://localhost:$(PORT)/docs)
	$(BIN)/uvicorn adapters.http.app:app --reload --reload-exclude $(abspath $(VENV)) --port $(PORT)

test: ## run the test suite
	$(BIN)/python -m pytest
