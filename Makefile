# Mosca — judge-facing commands. Needs Python 3.11+ only. No API keys.
PY_SYS ?= $(shell for p in python3.13 python3.12 python3.11 python3; do \
            command -v $$p >/dev/null 2>&1 && $$p -c 'import sys; sys.exit(sys.version_info < (3, 11))' && echo $$p && break; done)
VENV   := .venv
PY     := $(VENV)/bin/python
RUN    := PYTHONPATH=src $(PY)
STORE  := store/mosca.rl

.PHONY: help demo test experiment verify-handshake mcp rebuild figures clean-venv

help:
	@echo "make demo | test | experiment | verify-handshake | mcp | rebuild"

$(VENV)/.ok: requirements.lock
	@test -n "$(PY_SYS)" || (echo "Python 3.11+ not found" && exit 1)
	@echo "creating .venv with $(PY_SYS) and installing pinned dependencies…" >&2
	@$(PY_SYS) -m venv $(VENV)
	@$(PY) -m pip install -q --upgrade pip
	@$(PY) -m pip install -q -r requirements.lock
	@touch $@

demo: $(VENV)/.ok            ## Q1–Q4 from the committed store (no rebuild)
	@mkdir -p results
	@$(RUN) -m mosca.cli demo --store $(STORE) --out results/demo_output.txt

test: $(VENV)/.ok            ## pytest
	@$(RUN) -m pytest

experiment: $(VENV)/.ok      ## A/B/C × 30 seeds × p_strict sweep -> results/experiment.json + figures
	@$(RUN) experiments/run.py

figures: $(VENV)/.ok         ## redraw figures from results/experiment.json
	@$(RUN) experiments/figures_only.py

verify-handshake: $(VENV)/.ok  ## real OpenSSL >= 3.5 handshakes for a sample of pairs
	@$(RUN) -m mosca.cli verify-handshake --store $(STORE)

mcp: $(VENV)/.ok             ## print the Claude Code line, then serve MCP over stdio
	@echo "Add to Claude Code (run from this directory):"
	@echo "  claude mcp add mosca -e PYTHONPATH=$(CURDIR)/src -- $(CURDIR)/$(PY) -m mosca.mcp_server --store $(CURDIR)/$(STORE)"
	@echo "Serving on stdio (Ctrl-C to stop)…" >&2
	@$(RUN) -m mosca.mcp_server --store $(STORE)

rebuild: $(VENV)/.ok         ## raw data -> model -> fresh store (temp file + atomic move)
	@$(RUN) -m mosca.cli rebuild --store $(STORE)

clean-venv:
	rm -rf $(VENV)
