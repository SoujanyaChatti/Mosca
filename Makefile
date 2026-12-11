# Mosca — judge-facing commands. Needs Python 3.11+ only. No API keys.
PY_SYS ?= $(shell for p in python3.13 python3.12 python3.11 python3; do \
            command -v $$p >/dev/null 2>&1 && $$p -c 'import sys; sys.exit(sys.version_info < (3, 11))' && echo $$p && break; done)
VENV   := .venv
PY     := $(VENV)/bin/python
RUN    := PYTHONPATH=src $(PY)
STORE  := store/mosca.rl

.PHONY: help demo test experiment verify-handshake mcp rebuild figures explorer serve video clean-venv

help:
	@echo "make demo | test | explorer | serve | experiment | verify-handshake | mcp | rebuild"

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

explorer: $(VENV)/.ok        ## graph + Q1–Q4 -> explorer/index.html (self-contained, offline)
	@$(RUN) -m mosca.cli explorer --store $(STORE)

video: $(VENV)/.ok           ## 2-min demo video -> video/out/mosca-demo.mp4 (needs Node 18+, Chrome; voice: Kokoro TTS, local)
	@$(RUN) video/build_data.py
	@test -x video/.tts/bin/python || ($(PY_SYS) -m venv video/.tts && video/.tts/bin/pip install -q -r video/requirements-tts.txt)
	@cd video && npm ci --silent && node render.mjs plan && node render.mjs render

RELATE ?= $(shell command -v relate 2>/dev/null || echo $(HOME)/.local/bin/relate)
serve:                       ## official Relate CLI: Bolt :7687 + HTTP :7474 on the store, read-only, loopback only
	@test -x "$(RELATE)" || (echo "Relate CLI not found: curl -sSfL https://relatedb.ai/install.sh | sh" && exit 1)
	@echo "Read-only, 127.0.0.1 only. Bolt: bolt://localhost:7687  HTTP: http://localhost:7474  user neo4j / password mosca-local"
	@echo "Try it: open https://browser.neo4j.io and connect to bolt://localhost:7687 (Ctrl-C to stop)"
	@DO_NOT_TRACK=1 $(RELATE) serve --database $(STORE) --read-only --bolt 7687 --http 7474 --auth neo4j:mosca-local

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
