# Mosca
Which of your data will quantum computers read first — and the order to fix it.

![ci](../../actions/workflows/ci.yml/badge.svg)

## Use case
Post-quantum migration is a graph problem. Every scanner looks at one repo and prints a
list, but the risk lives **between** services:

1. **Connections are two-sided.** TLS 1.3 gets post-quantum key exchange only if client *and*
   server share a PQ group. If not, it **silently falls back** to classical: the service
   looks upgraded, but its traffic can still be harvested now and decrypted later.
2. **Hops chain.** A TLS-terminating proxy splits one call into two connections; data is only
   as safe as its weakest hop.
3. **Exposure travels with data.** Long-lived secrets are exposed on every hop they cross.

Mosca's inequality says data is at risk if **x + y > z** (x = years it must stay secret,
y = years to migrate, z = years until a cryptographically relevant quantum computer).
Everyone plugs in one guessed y for the whole company. **Mosca computes y per data asset
from the graph**: the longest chain of upgrades that must finish before every hop carrying
that data is PQ-safe. It then answers four questions on a real system (the
[OpenTelemetry Demo](https://github.com/open-telemetry/opentelemetry-demo), 18 services, 24 connections,
Go, Java/Kotlin, .NET, C++, Ruby, TypeScript, PHP, Python, Rust):

| | Question | Answer from the committed graph (z = 2033) |
|---|---|---|
| Q1 | Which data is exposed, and why? | **customer-pii: x 10 + y 2.0 − z 7 = +5.0 years at risk.** y is set by `accounting->kafka`: Kafka's official image runs Java 25 (no hybrid TLS); the fix waits on a Kafka image on JDK 27. Session ids rank *not at risk*. |
| Q2 | Which connections silently fall back? | **10 of 24.** E.g. Go 1.27 checkout (PQ by default) → Kafka (JSSE 25) negotiates X25519; Postgres 19 runs OpenSSL 3.5 (PQ by default) but its own `ssl_groups` default (`X25519:prime256v1`) hides it. |
| Q3 | Which single upgrade removes the most exposure? | Counterfactual (apply → recompute → **rollback**): **`upg:kafka`, 1.0 year**; with its coupled partner fraud-detection, 3.25 years. Naive degree ranking picks the Envoy config, which removes **0.0**. |
| Q4 | In what order, and is it in time? | Two waves finishing mid-2029, before NIST IR 8547's 2030 deadlines (under assumed efforts). |

And it makes coding agents consult the graph before they touch crypto: an MCP server with
`preflight`, atomic `claim` and gated `complete`, plus a seeded experiment measuring what that
buys (below).

## How it uses Relate
- Mode: single file (`store/mosca.rl`)
- Why this mode: one inspectable, git-committable artifact; judges open it directly; experiments copy it per trial.
- What the graph models: services, reified connections, TLS stacks and their PQ groups, data flows, crypto assets, upgrade tasks and their prerequisites, agent claims and evidence.

Relate is both the system of record and the coordination layer:

| Relate capability | Where Mosca uses it |
|---|---|
| Property graph with reified relationships | `(:Connection)` is a node with `CLIENT`/`SERVER` edges so it can carry negotiation state, be blocked by tasks, carry data flows and evidence. |
| Variable-length paths + `reduce()` | y = longest remaining `REQUIRES*` chain, summed in Cypher (`queries/exposure.cypher`, `critical_path.cypher`). |
| Explicit transactions + rollback | Every write is one transaction; Q3 and `whatif` apply upgrades, recompute and **roll back**; `cypher_read` always rolls back. |
| Uniqueness constraints (enforced) | Stable ids on every node type (`queries/schema.cypher`). |
| Single writer per store | Turned into a pattern: a **single-writer graph broker** that owns the only connection and serialises agents (below). |
| Single-file `.rl` | Committed store; each experiment trial copies it. |

All 40 product queries live in [`queries/`](queries), one purpose per file, with a header.

## Setup and run
Requirements: Python 3.11+ and `make`. No API keys, no Docker, no network after install.

```bash
git clone <this repo> && cd mosca
make demo        # creates .venv, installs pinned deps, prints Q1–Q4 from the committed store
make test        # 36 tests (~15 s)
open explorer/index.html   # the graph, offline, in your browser (xdg-open on Linux)
```
Optional:
```bash
make explorer            # regenerate explorer/index.html from the store (<5 s)
make experiment          # A/B/C agents × 30 seeds × p_strict sweep → results/ (~90 s)
make verify-handshake    # real OpenSSL ≥ 3.5 handshakes for a sample of pairs (skips if older)
make rebuild             # raw data → fresh store/mosca.rl (deterministic, <1 s)
make mcp                 # prints the `claude mcp add` line and serves MCP over stdio
make serve               # Relate's own Bolt/HTTP server on the store (read-only), for Neo4j Browser
./mosca --help           # exposure | fallback | best-upgrade | waves | explain | peers | preflight | whatif | query | explorer
```

## Where the data lives
| Path | What |
|---|---|
| `store/mosca.rl` | **The graph** (Relate single-file store, ~2 MB). `make demo` reads it; it never changes unless you `make rebuild`. |
| `data/raw/otel-demo/` | Vendored subset of the OpenTelemetry Demo at a pinned commit (`data/SOURCES.md`). |
| `data/raw/cbom/` | CycloneDX 1.7 CBOMs from `cbomkit-theia` over each service's base image (gzipped). |
| `data/pqc_support.yaml` | PQ capability matrix — every row cites an official source and is `verified`. |
| `data/assumptions.yaml`, `data/scenario/native-tls.yaml` | Everything assumed: x per asset, effort per task kind, z presets, the scenario. |
| `queries/` | Every Cypher query the product runs. |
| `results/` | `demo_output.txt`, `experiment.json`, `handshakes.json`, `figures/`. |
| `explorer/` | `index.html` (generated, committed snapshot) and `template.html` (its source). |
| `video/` | The 2-minute demo video as code: a scripted screen recording of the explorer (`demo.mjs`) between animated scenes (`scenes.html`), narration in `narration.json`, rendered by `render.mjs` (headless Chrome + ffmpeg). Animated figures come from `data.js`, exported from the store; `tests/test_video.py` checks the spoken numbers against it. `make video` (Node 18+, Chrome; the voice model downloads once, ≈340 MB) → `video/out/mosca-demo.mp4`. |

### See it: the explorer
![Mosca explorer: the headline finding, key figures, and Mosca's inequality drawn per data asset against z = 2033](docs/img/explorer.png)

`explorer/index.html` is one self-contained file (no server, no network, no CDN). `make explorer`
exports it from `store/mosca.rl` through the same broker and `queries/` the CLI uses; a test fails
if the committed page drifts from the store. It opens on the finding (the data asset with the most exposure at the chosen z) and
Mosca's inequality drawn per asset: migration time y, then secrecy time x, against quantum day z,
with the overrun in red. Light and dark themes follow the system setting. What you can do in it:
- **Silent fallback, animated:** pick any of the 10 fallbacks and watch TLS 1.3 walk the client's
  group list until the server accepts one (e.g. checkout offers three ML-KEM groups; Kafka on
  Java 25 accepts none, so they settle on X25519), with the fix chain and the real OpenSSL result.
- **Service graph** coloured by the negotiated group: green = hybrid ML-KEM, amber dashes = silent
  fallback, red dashes = neither side can. Click a connection to see both sides' group lists with the
  negotiated group highlighted, the fix chain, the data it carries and the file:line it came from.
- **Q1** Mosca's inequality as bars (x + y against z), with z switchable 2030 / 2033 / 2035. Click an
  asset to trace every hop it crosses.
- **Fix first (Q3):** click a candidate, or *Replay the best fix*, to replay its counterfactual across
  the whole page: the headline, the timeline (before → after), the figures and the graph all update,
  from results computed by applying the upgrade in a Relate transaction and rolling it back.
- **Q4** waves on a timeline against the NIST IR 8547 deadlines.

Every state is a link, e.g. `explorer/index.html#tab=q3&whatif=upg:kafka` or
`#asset=customer-pii&conn=checkout->kafka`. No database runs in the browser: the page is a snapshot.

---

## 60-second tour
```bash
./mosca fallback                 # Q2: 10 connections look upgraded and aren't — with both sides' group lists
./mosca exposure --z 2030        # Q1 at an earlier CRQC: payment-card flips to at-risk too
./mosca explain customer-pii     # every hop the PII crosses, its state, its blockers, and the proto field that proves the flow
```

## Inspect with the official Relate CLI
`store/mosca.rl` is a standard Relate single-file bundle. Verified with the Relate CLI v1.5.0 (the
same version as the pinned `relate-db`), locally and in CI:
```bash
curl -sSfL https://relatedb.ai/install.sh | sh        # installs ~/.local/bin/relate (signature-checked)
relate info -d store/mosca.rl                          # 1,479 nodes, 1,614 relationships, 13 indexes
relate --read-only -d store/mosca.rl "MATCH (d:DataAsset)-[f:FLOWS_OVER]->(c:Connection) WHERE c.state <> 'pq' RETURN d.name, c.id, c.group"
relate query --read-only -d store/mosca.rl             # interactive Cypher shell
```
Keep `--read-only`: every read-only `mosca` command also opens the store read-only, so these run
side by side (a writer open is refused with `storage locked` while any reader holds the store).
`make demo` and every CLI read leave `store/mosca.rl` byte-identical; CI checks it. The Relate CLI
sends anonymous usage metrics by default; prefix commands with `DO_NOT_TRACK=1` or run
`relate telemetry off` to opt out.

**Browse it in Neo4j Browser, or query it over Bolt / HTTP / MCP** with Relate's own server:
```bash
make serve    # relate serve --read-only --bolt 7687 --http 7474 --auth neo4j:mosca-local (loopback only)
```
Then connect any Bolt client to `bolt://localhost:7687` as `neo4j` / `mosca-local` (a local-only
password for a read-only server; writes are refused), e.g. Neo4j Browser at https://browser.neo4j.io,
and try `MATCH p=(:DataAsset {name:'customer-pii'})-[:FLOWS_OVER]->(:Connection)-[:CLIENT|SERVER]->(:Service) RETURN p`.
Verified with the official `neo4j` Python driver over Bolt and with `curl` against the HTTP Query API;
the Neo4j Browser connection itself was not tested here. Relate's built-in MCP server works on the
same file (`relate serve --mcp stdio --database store/mosca.rl --read-only`: tools `read_cypher`,
`get_schema`); Mosca's own MCP server (below) adds the domain tools. Always pass `--auth`: without
it `relate serve` writes a generated password to `store/mosca.rl.auth-token` (gitignored).

## Connect your coding agent (MCP)
```bash
make mcp    # prints the exact line, e.g.:
claude mcp add mosca -e PYTHONPATH=$PWD/src -- $PWD/.venv/bin/python -m mosca.mcp_server --store $PWD/store/mosca.rl
```
Tools: `exposure_report`, `explain`, `peers`, `preflight` (GO / HOLD / COORDINATE),
`claim` (atomic, coupled pairs together), `complete` (refuses unless the post-change
negotiation is PQ; records a FalseDone), `whatif` (rolled back), `next_best_upgrade`,
`waves`, `cypher_read` (read-only). Agent writes go to `store/mosca.session.rl`, a copy, so
the committed store stays the reproducible baseline (`--in-place` to opt out).

Ask Claude Code *"make checkout PQ-only"* and it gets:
```
HOLD: pq_strict would break: checkout->kafka (peer kafka on jsse-25 offers [X25519, secp256r1, …])
```

## The experiment and results
**Question:** does giving migration agents a shared, transactional context graph reduce
migration harm? K = 4 rule-based agents, a seeded deterministic scheduler, tasks taking 2–5
steps, 30 seeds per cell, every trial on its own copy of the store.

- **A — isolated:** a competent agent with full access to its own repos, no cross-service
  context; sometimes sets PQ-only "to be safe" (probability `p_strict`); declares done from
  local config; reverts strict 3 steps after an outage it caused.
- **B — graph-read:** `peers`/`preflight` first; strict only on GO; declares done only if the
  computed negotiation is PQ; no claims.
- **C — graph + transactions:** B plus atomic claims of coupled pairs and gated `complete`.

| p_strict | | broken peak | false "done" | duplicate tasks | steps to zero exposure |
|---|---|---|---|---|---|
| 0.0 | A isolated | 0.00 ± 0.00 | 2.00 ± 0.00 | 0.0 | 14.3 |
|  | B graph-read | 0.00 ± 0.00 | 0.00 ± 0.00 | 11.3 | 16.1 |
|  | C graph + txn | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.0 | 17.8 |
| 0.1 | A isolated | 0.47 ± 0.78 | 2.00 ± 0.00 | 0.0 | 14.3 |
|  | B graph-read | 0.00 ± 0.00 | 0.00 ± 0.00 | 11.6 | 16.0 |
|  | C graph + txn | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.0 | 17.8 |
| 0.3 | A isolated | 0.63 ± 0.81 | 2.00 ± 0.00 | 0.0 | 14.3 |
|  | B graph-read | 0.00 ± 0.00 | 0.00 ± 0.00 | 10.9 | 15.8 |
|  | C graph + txn | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.0 | 17.8 |
| 0.5 | A isolated | 1.40 ± 0.72 | 2.00 ± 0.00 | 0.0 | 14.3 |
|  | B graph-read | 0.00 ± 0.00 | 0.00 ± 0.00 | 12.2 | 16.2 |
|  | C graph + txn | 0.00 ± 0.00 | 0.00 ± 0.00 | 0.0 | 17.8 |

![false done](results/figures/false_done.png)
![broken](results/figures/broken_over_time.png)
![exposure](results/figures/exposure_remaining.png)

**Read honestly:** the graph removes harm, not time. A breaks connections whenever it goes
strict and reports 2 tasks "done" in every run while their connections still negotiate
X25519. B and C never do. B wastes work on duplicates because nothing stops two agents
picking the same task; C's claims remove that. But C reaches zero exposure *later* than A:
one agent works both halves of a coupled pair in sequence, and A never waits for its peers.
Full data: `results/experiment.json`.

**Reality anchor:** `make verify-handshake` ran 20 real handshakes (OpenSSL 4.0.3,
`s_server`/`s_client` with each side's measured group list): **20/20 agree with the model**,
including every "PQ-only client vs classical server → handshake failure".

![degree vs counterfactual](results/figures/degree_vs_counterfactual.png)

## What's measured vs assumed
| Number | Provenance | Source |
|---|---|---|
| Services, connections, protocols | measured | compose files, `.env`, Envoy template (file:line on every edge) |
| "24 of 24 hops plaintext as shipped" | measured | no TLS config on any client; Kafka `PLAINTEXT`; Postgres `sslmode=disable` |
| Runtime and TLS library per service | measured (payment's Node 24 minor: computed; shipping's rustls: assumed) | Dockerfile final stage + `data/pqc_support.yaml` |
| PQ groups per library, defaults, overrides | measured (cited) | release notes / source at tag / package index — all rows `verified: true` |
| Negotiated group, fallback, broken | computed | `model/negotiate.py`; checked 20/20 against real OpenSSL |
| Which data flows over which hop | measured (proto fields, entity classes) / assumed (browser hops) | `pb/demo.proto`, `Entities.cs` |
| TLS 1.3 on every hop | **assumed** | the `native-tls` scenario |
| x per data asset | **assumed** | `data/assumptions.yaml` |
| Effort per task kind, vendor wait | **assumed** | `data/assumptions.yaml` |
| y, exposure, Q3 ranking, waves | computed (from the above) | `queries/exposure.cypher`, `analysis/` |
| z (CRQC arrival) | **assumed** user parameter (2030 / 2033 / 2035) | never a NIST date |
| NIST deadlines | measured | NIST IR 8547 final (Oct 2026) |
| Crypto assets (certs, keys) | measured | `cbomkit-theia` CBOMs: the repo + every service's base image (18) |

Every number in CLI output carries its tag, e.g. `y=2.00y [computed]`, `x=10.0y [assumed]`.

## Crypto model
Confidentiality (key establishment, HNDL) is the ranking; authenticity is inventoried
separately and never mixed in. A hop is PQ-safe iff TLS 1.3 **and** the negotiated group is
PQ; hybrids (X25519MLKEM768 …) count as safe; TLS 1.2 never does. Negotiated group = first
group in the client's order that the server accepts. z is a user parameter, never a NIST
date. Details and simplifications: [`docs/CRYPTO_MODEL.md`](docs/CRYPTO_MODEL.md).

## Single-writer graph broker
Relate allows one writer per store and connections are thread-affine; the MCP SDK runs
tools on worker threads. So [`graph/broker.py`](src/mosca/graph/broker.py) owns the **only**
`relate.connect()` in the process on one dedicated thread, and every caller — CLI, MCP
tools, simulator, analysis — submits work through a queue. Every write op is one explicit
transaction (`autocommit=False` → `commit()`); a failed precondition raises a `Refusal`,
which rolls back and returns a structured reason. That is what makes "claim both ends of a
connection or neither" and "done only if the handshake is PQ" atomic for many agents.

## Reused code and data
| | License |
|---|---|
| OpenTelemetry Demo (vendored subset, pinned commit) | Apache-2.0 |
| cbomkit-theia (used as a tool; outputs committed) | Apache-2.0 |
| relate-db, mcp, typer, PyYAML, matplotlib, pytest (dependencies) | see each package |
| puppeteer-core, ffmpeg-static (video rendering only, `video/package.json`; not used by the product) | Apache-2.0 / GPL-3.0-or-later |
| kokoro-onnx + Kokoro-82M weights (video voice-over only, `video/requirements-tts.txt`) | MIT / Apache-2.0 |

## AI use disclosure
Claude Code (Anthropic) wrote most of the code, queries, tests and docs in this repo under
human direction; Claude was used for planning. Capability facts were checked by fetching
official sources, not taken from model memory. **No LLM is in the product's core path:**
`make demo`, the tests, the experiment agents (rule-based) and the MCP server run without any
model or API key.

The demo video was also made with Claude Code: it wrote the animation code (`video/scenes.html`),
the script that drives the explorer for the screen recording (`video/demo.mjs`), the narration
and the renderer under human direction. The voice-over is synthetic: Kokoro-82M
(open-weight text-to-speech, Apache-2.0, run locally), voice `af_heart`. No generative video,
image or music model was used; every frame is drawn by our own code from numbers in
`store/mosca.rl` and `results/`.

## Limitations
- The PQC analysis is a **scenario** (TLS 1.3 everywhere via each runtime's stack); the demo
  as shipped is plaintext.
- One TLS library per service; app-level group overrides only where measured (Envoy,
  PostgreSQL).
- Efforts and x are assumptions; the top-3 ranking is stable under ×0.5 / ×1.5 efforts, but
  the absolute years are not forecasts.
- The handshake check uses OpenSSL to emulate each side's group list, not each service's own
  TLS implementation.
- The experiment's agents are rule-based; the effect sizes are specific to this system.
- The explorer is a static snapshot of the committed store, not a live query interface; use
  `./mosca query` or the MCP `cypher_read` tool for ad-hoc Cypher.
- Not yet done: the `cbom-to-graph` Relate extension (S-4), security-engineer review of the
  crypto model.

Apache-2.0. Topics: `relate`, `relate-neo4j-hackathon`.
