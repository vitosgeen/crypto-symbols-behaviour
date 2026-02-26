VENV = venv
PYTHON = $(VENV)/bin/python3
PIP = $(VENV)/bin/pip

.PHONY: help install run clean venv build

help:
	@echo "TradeLog Pattern Analyzer (TPA) Makefile"
	@echo ""
	@echo "Usage:"
	@echo "  make venv       Create virtual environment"
	@echo "  make install    Install dependencies in venv"
	@echo "  make run        Run analysis for BTCUSDT (default)"
	@echo "  make analyze    Run analysis for a specific symbol (usage: make analyze SYMBOL=SOLUSDT)"
	@echo "  make build      Create a standalone executable file"
	@echo "  make clean      Remove temporary files, build artifacts and venv"

venv:
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip

install: venv
	$(PIP) install -r requirements.txt

run:
	$(PYTHON) main.py --symbol BTCUSDT --report

# usage: make analyze SYMBOL=SOLUSDT
analyze:
	$(PYTHON) main.py --symbol $(SYMBOL) --report

build:
	$(VENV)/bin/pyinstaller --onefile --noconsole --name TPA_Intelligence --collect-all xgboost --collect-all sklearn main.py

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf dist build TPA_Intelligence.spec
	rm -rf $(VENV)
