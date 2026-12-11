<div align="center">

# Mosca

### Your services look quantum-safe. 10 of 24 connections silently fall back, and nothing logs it.

**A [Relate](https://relatedb.ai) context graph that finds the connections which only *look*
post-quantum, tests every fix in a rolled-back transaction, and stops AI coding agents from breaking
each other's crypto changes.**

**Checked against reality: 20 of 20 real OpenSSL handshakes agree with Mosca's model.**

<sub>The graph is the real OpenTelemetry Demo (18 services, 24 connections): real code, real Dockerfiles,
real TLS libraries and configs, each edge cited to a file and line. One thing is a scenario: TLS 1.3 on
every hop. As shipped, the demo's internal hops are plaintext.</sub>

[![ci](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)
![Relate: single file](https://img.shields.io/badge/Relate-single--file%20store-e4002b)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-111)
![No API keys](https://img.shields.io/badge/API%20keys-none-111)
![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-111)

### [▶ Try the live explorer](https://durgapritam.github.io/Mosca/) · [Watch the 2-minute demo](https://youtu.be/g2YhnNUONI4) · [Run it in 3 commands](#run-it-locally)

[![Mosca demo video](https://img.youtube.com/vi/g2YhnNUONI4/maxresdefault.jpg)](https://youtu.be/g2YhnNUONI4)

</div>

---

### See it in Relate in one command (no clone)

```bash
curl -sSfL https://relatedb.ai/install.sh | sh     # Relate CLI, signature-checked
relate --load https://github.com/SoujanyaChatti/Mosca/raw/main/store/mosca.rl \
  "MATCH (c:Connection {fallback: true})-[:CLIENT]->(a:Service), (c)-[:SERVER]->(b:Service)
   RETURN a.name AS client, b.name AS server, c.group AS negotiated, c.reason AS why"
```

Ten rows come back: every connection that falls back to breakable key exchange, and why, e.g.
`checkout → kafka · X25519 · server library has no PQ group`. The store is fetched to a temp copy and
loaded in memory; nothing is written.

## Why this needs a graph

Encrypted traffic recorded today can be read once a quantum computer exists ("harvest now, decrypt
later"), and NIST deprecates today's key exchange after 2030. So teams are upgrading TLS libraries,
**one service at a time**. But quantum-safe key exchange only happens when **both ends** of a
connection support it. When they don't, the connection quietly falls back to the old, breakable
kind, with no error and no log line. A scanner that reads one repo can't see that; the risk lives
**between** services.

**Who it's for:** the platform or security team that has to answer *"which of our data is still
readable if a quantum computer arrives in 2030, and what do we fix first?"* before NIST's 2030
deprecation, while AI coding agents are already changing crypto settings across the repo.

Mosca puts the services, their connections, their TLS stacks, the data each hop carries and the
upgrade tasks into **one Relate graph**, and uses it three ways:

- **To find what's exposed**, with Cypher path queries: which data stays readable longest, and why.
- **To test fixes before anyone makes them**: apply an upgrade inside a Relate transaction,
  recompute the whole graph, roll back. The committed store never changes.
- **To coordinate AI coding agents**: before an agent changes crypto it asks the graph (GO / HOLD);
  claims and "done" are atomic transactions, so agents can't break each other's work or report false
  completions. In a seeded experiment, isolated agents filed 2 false "done" reports per run; agents
  using the graph filed 0.

## What Mosca finds

Mosca loads a real 18-service system, the [OpenTelemetry Demo](https://github.com/open-telemetry/opentelemetry-demo)
(Go, Java/Kotlin, .NET, C++, Ruby, TypeScript, PHP, Python, Rust), into one Relate file and answers
four questions. Every answer below is computed from the committed graph (`store/mosca.rl`) at z = 2033:

| | Question | Answer |
|---|---|---|
| **Q1** | Which data is exposed first, and why? | **Customer email and address: +5.0 years at risk.** Mosca's inequality x + y − z: secret for 10 years, plus **2.0 years to migrate (computed from the graph)**, minus 7. The 2.0 comes from `accounting->kafka`: Kafka's official image runs Java 25, which has no hybrid TLS, and the fix waits on a Kafka image built on JDK 27. Session IDs rank *not at risk*. |
| **Q2** | Which connections silently fall back? | **10 of 24.** Checkout (Go 1.27, post-quantum by default) → Kafka (Java 25) settles on X25519. Postgres 19 runs OpenSSL 3.5, which is post-quantum by default, but its own `ssl_groups` default hides it. |
| **Q3** | Which single fix removes the most exposure? | Applying each upgrade **inside a Relate transaction, recomputing, and rolling back**: Kafka plus its coupled partner fraud-detection removes **3.25 years**. Counting connections ("fix the busiest node") picks the Envoy config, which removes **0.0**. |
| **Q4** | In what order, and in time? | Two waves, done by mid-2029, before NIST's 2030 deadline (under assumed efforts). |

And it **stops coding agents from breaking things**: an MCP server lets an agent check the graph before
touching crypto. Ask Claude Code to *"make checkout post-quantum only"* and it gets
`HOLD: pq_strict would break: checkout->kafka`.

<p align="center"><img src="docs/img/explorer-fix.gif" width="860" alt="The explorer: picking the best fix replays its rolled-back transaction across the page; the headline drops from 5 to 3.5 years"></p>
<p align="center"><sub>The explorer, recorded: pick the best fix, and the page replays its rolled-back transaction. The headline drops from 5 to 3.5 years.</sub></p>

---

## Run it locally

**You need:** Python 3.11+ and `make` (macOS or Linux; on Windows use WSL). No Docker, no database
server, no API keys, no network after install.

```bash
git clone https://github.com/SoujanyaChatti/Mosca.git && cd Mosca
make demo                  # creates .venv, installs pinned deps (first run only), prints Q1–Q4
open explorer/index.html   # the interactive explorer, offline (Linux: xdg-open), same as the live link above
make test                  # 38 tests
```

`make demo` reads the committed graph and prints every answer with its provenance:

```text
Q1  Exposure — which data will a quantum computer read first?   z_year=2033 → z=7.0y [assumed]   exposure = x + y − z

  asset          x                y                 exposure                   unsafe hops                              y set by (hop → task chain)
  customer-pii   10.0y [assumed]  2.00y [computed]  +5.00y AT RISK [computed]  6/10 [computed; flows assumed+measured]  accounting->kafka→upg:kafka→vendor:kafka-image-jdk27
  order-records  7.0y [assumed]   2.00y [computed]  +2.00y AT RISK [computed]  4/6 [computed; flows measured]           accounting->kafka→upg:kafka→vendor:kafka-image-jdk27
  payment-card   5.0y [assumed]   0.50y [computed]  -1.50y ok [computed]       2/4 [computed; flows assumed+measured]   load-generator->frontend-proxy→upg:load-generator
  …
```
Full output: [`results/demo_output.txt`](results/demo_output.txt).

### Then try

```bash
./mosca fallback                          # Q2: the 10 connections that look upgraded and aren't, with both sides' group lists
./mosca exposure --z 2030                 # Q1 if the quantum computer comes earlier: payment-card turns at-risk too
./mosca explain customer-pii              # every hop the data crosses, its state, its blockers, and the proto field proving the flow
./mosca preflight checkout pq_strict      # what an agent hears before changing crypto → HOLD
./mosca whatif upg:kafka                  # exposure after a fix, computed in a transaction and rolled back
./mosca query "MATCH (c:Connection) WHERE c.state <> 'pq' RETURN c.id, c.group"   # read-only Cypher
./mosca --help                            # all commands
```

| More | What it does |
|---|---|
| `make serve` | Relate's own server on the store, read-only: Bolt `:7687` + HTTP `:7474` (user `neo4j`, password `mosca-local`, loopback only) |
| `make mcp` | Prints the `claude mcp add …` line and serves Mosca's MCP tools to your coding agent |
| `make experiment` | Re-runs the agent experiment: 3 conditions × 30 seeds × 4 settings (~90 s) |
| `make verify-handshake` | Real OpenSSL ≥ 3.5 handshakes for 20 connection pairs, checked against the model (skips cleanly on older OpenSSL) |
| `make rebuild` | Raw data → a fresh `store/mosca.rl` (deterministic, < 1 s) |
| `make explorer` | Regenerates `explorer/index.html` from the store |
| `make video` | Re-renders the demo video from the store (needs Node 18+ and Chrome) |

---

## The explorer

**Live: [durgapritam.github.io/Mosca](https://durgapritam.github.io/Mosca/)** (or open
`explorer/index.html` locally). It is **one self-contained file**: no server, no network, no CDN. `make explorer`
exports it from `store/mosca.rl` through the same broker and Cypher queries the CLI uses, and a test
fails if the committed page drifts from the store.

<p align="center"><img src="docs/img/explorer.png" width="860" alt="Mosca explorer: the computed headline, key figures, and Mosca's inequality drawn per data asset against z = 2033"></p>

- **The headline is computed:** the data asset with the most exposure at the chosen quantum year.
  Switch z between 2030, 2033 and 2035 and every number recomputes.
- **Mosca's inequality per data asset:** y (migrate, hatched), then x (stay secret, grey), against z,
  with the overrun in red. Click a row to trace that data through the graph.
- **The silent fallback, animated:** pick any of the 10 fallbacks and watch TLS 1.3 walk the
  client's list until the server accepts a group, with the fix chain and the real OpenSSL result.
- **The graph:** each hop drawn by what it negotiates: solid = post-quantum (hybrid ML-KEM),
  red dashes = silent fallback, red dots = neither side can. Click a hop for both sides' group lists,
  the data it carries and the `file:line` it came from.
- **Fix first:** click a candidate, or *Replay the best fix*. The headline, timeline, figures and
  graph all show the world after that fix, computed by applying it in a Relate transaction and rolling back.
- **Waves:** the migration plan against NIST IR 8547's deadlines.

Every state is a link, e.g. `explorer/index.html#tab=fix&whatif=upg:kafka` or
`#asset=customer-pii&conn=checkout->kafka`.

<p align="center"><img src="docs/img/explorer-z.gif" width="720" alt="Switching the quantum year in the explorer recomputes the headline"></p>

---

## How it uses Relate

- **Mode:** single file, [`store/mosca.rl`](store/mosca.rl) (~2 MB, committed).
- **Why this mode:** one inspectable, git-committable artifact. Judges open the exact graph behind
  every result with `./mosca` or the official `relate` CLI, with no server to start. Each experiment
  trial copies it, and every what-if is a rolled-back transaction, so the committed file stays
  byte-identical (CI checks it).
- **What the graph models:** services, connections (reified as nodes), runtimes, TLS libraries and
  the groups they support, negotiated groups, data flows, crypto assets, upgrade tasks with
  prerequisites, and evidence from real handshakes.

```mermaid
flowchart LR
  DA["DataAsset (5)"] -- FLOWS_OVER --> C["Connection (24)"]
  C -- CLIENT --> S["Service (18)"]
  C -- SERVER --> S
  C -- NEGOTIATES --> G["Group (14)"]
  C -- BLOCKED_BY --> T["Task (11)"]
  C -- EVIDENCED_BY --> E["Evidence (20)"]
  S -- RUNS --> R["Runtime (19)"]
  R -- USES_TLS --> L["TlsLib (9)"]
  L -- SUPPORTS --> G
  S -- USES_CRYPTO --> CA["CryptoAsset (1,359)"]
  T -- TARGETS --> S
  T -- REQUIRES --> T
  T -- COUPLED_WITH --> T
```

Relate is both the **system of record** and the **coordination layer**:

| Relate capability | Where Mosca uses it |
|---|---|
| Property graph with reified relationships | A `Connection` is a node, so it can carry negotiation state, be blocked by tasks, and carry data flows and evidence. |
| Variable-length paths + `reduce()` | y = the longest remaining `REQUIRES*` chain behind a hop, summed in Cypher ([`exposure.cypher`](queries/exposure.cypher), [`critical_path.cypher`](queries/critical_path.cypher)). |
| Explicit transactions + rollback | Every write is one transaction. Q3 and `whatif` apply upgrades, recompute and **roll back**. `cypher_read` always rolls back. |
| Uniqueness constraints | Stable ids on every node type ([`schema.cypher`](queries/schema.cypher)). |
| Single writer per store | Turned into a pattern: a **single-writer graph broker** that owns the only connection and serialises agents. |
| Read-only opens | Every read path opens the store read-only, so `./mosca`, `make demo` and the `relate` CLI can all read the store at once. |

All 40 Cypher queries the product runs live in [`queries/`](queries), one purpose per file, each with a header.

### Open the store with the official Relate CLI

`store/mosca.rl` is a standard Relate single-file store. Verified with Relate CLI v1.5.0 (the same
version as the pinned `relate-db`), locally and in CI:

```bash
curl -sSfL https://relatedb.ai/install.sh | sh          # installs ~/.local/bin/relate (signature-checked)
relate info -d store/mosca.rl                            # 1,479 nodes, 1,614 relationships, 13 indexes
relate --read-only -d store/mosca.rl "MATCH (d:DataAsset)-[f:FLOWS_OVER]->(c:Connection) WHERE c.state <> 'pq' RETURN d.name, c.id, c.group"
relate query --read-only -d store/mosca.rl               # interactive Cypher shell
```

Keep `--read-only`: a writer open is refused (`storage locked`) while any reader holds the store. The
Relate CLI sends anonymous usage metrics by default; prefix commands with `DO_NOT_TRACK=1` or run
`relate telemetry off`.

**Neo4j Browser, Bolt, HTTP or MCP:** `make serve` runs
`relate serve --read-only --bolt 7687 --http 7474 --auth neo4j:mosca-local` (loopback only; writes are
refused). Connect a Bolt client to `bolt://localhost:7687`, for example https://browser.neo4j.io, and try:

```cypher
MATCH p=(:DataAsset {name:'customer-pii'})-[:FLOWS_OVER]->(:Connection)-[:CLIENT|SERVER]->(:Service) RETURN p
```

We verified Bolt with the official `neo4j` Python driver and HTTP with `curl`; the Neo4j Browser
connection itself was not tested. Relate's built-in MCP server works on the same file
(`relate serve --mcp stdio --database store/mosca.rl --read-only`). Always pass `--auth`: without it,
`relate serve` writes a generated password next to the store (gitignored).

---

## How it works

```mermaid
flowchart LR
  A["Raw, cited data<br/>compose files · Dockerfiles · Envoy template<br/>proto files · CBOMs · capability matrix"] --> B["mosca rebuild<br/>ingest + negotiation model"]
  B --> C[("store/mosca.rl<br/>Relate single file")]
  C --> D["Cypher in queries/<br/>exposure · fallback · critical path"]
  D --> E["CLI · make demo"]
  D --> F["explorer/index.html"]
  D --> G["MCP server for agents<br/>preflight · claim · complete"]
  H["Real OpenSSL handshakes"] -. evidence .-> C
```

1. **Measure.** Topology from the demo's compose files, `.env` and Envoy template (a `file:line` on
   every edge); each service's runtime and TLS library from its Dockerfile's final stage; which data
   crosses which hop from the proto fields; crypto assets from `cbomkit-theia` CBOMs of all 18 images.
2. **Cite capabilities.** [`data/pqc_support.yaml`](data/pqc_support.yaml): which post-quantum
   groups each library version supports and enables by default. Every row cites an official
   source (release notes, source at tag) and is `verified: true`.
3. **Negotiate.** TLS 1.3 takes the first group in the client's order that the server accepts. Hybrids
   (X25519MLKEM768 …) count as safe; TLS 1.2 never does. Checked against 20 real OpenSSL handshakes: 20/20 agree.
4. **Compute in the graph.** y per data asset = the longest chain of remaining upgrades behind any
   unsafe hop it crosses, then exposure = x + y − z, all in Cypher.
5. **Ask what-ifs safely.** Apply a fix inside a transaction, recompute, roll back.

**Single-writer graph broker.** Relate allows one writer per store and connections are tied to the
thread that opened them, while the MCP SDK runs tools on worker threads. So
[`broker.py`](src/mosca/graph/broker.py) owns the **only** `relate.connect()` in the process, on one
dedicated thread, and every caller (CLI, MCP tools, simulator, analysis) queues work to it. Each
write is one explicit transaction; a failed precondition raises a `Refusal`, rolls back and returns a
structured reason. That makes "claim both ends of a connection or neither" and "done only if the
handshake is post-quantum" atomic, however many agents call it.

---

## Connect your coding agent (MCP)

```bash
make mcp    # prints the exact line for your checkout, e.g.:
claude mcp add mosca -e PYTHONPATH=$PWD/src -- $PWD/.venv/bin/python -m mosca.mcp_server --store $PWD/store/mosca.rl
```

| Tool | What it does |
|---|---|
| `preflight` | GO / HOLD / COORDINATE for a crypto change, before the agent makes it |
| `claim` | Atomically claims a task; coupled pairs are claimed together or not at all |
| `complete` | Refuses "done" unless the post-change negotiation is actually post-quantum |
| `whatif`, `next_best_upgrade` | Counterfactual exposure, rolled back |
| `exposure_report`, `explain`, `peers`, `waves` | The four questions, per asset or service |
| `cypher_read` | Read-only Cypher (write keywords rejected, always rolled back) |

Agent writes go to a copy (`store/mosca.session.rl`), so the committed store stays the reproducible
baseline (`--in-place` to opt out).

---

## Does the graph help agents? The experiment

**Question:** do migration agents cause less harm when they share a transactional context graph?
4 rule-based agents, a seeded deterministic scheduler, 30 seeds per setting, each trial on its own copy
of the store. `p_strict` is how often an isolated agent sets "post-quantum only" to be safe.

- **A, isolated:** a competent agent with full access to its own repos but no cross-service context.
- **B, graph-read:** checks `peers`/`preflight` first; declares done only if the computed negotiation is post-quantum.
- **C, graph + transactions:** B plus atomic claims of coupled pairs and gated `complete`.

Results at `p_strict` = 0.5 (all settings below):

| | broken connections (peak) | false "done" per run | duplicate tasks | steps to zero exposure |
|---|---|---|---|---|
| A isolated | 1.40 ± 0.72 | 2.00 ± 0.00 | 0.0 | **14.3** |
| B graph-read | 0.00 | 0.00 | 12.2 | 16.2 |
| C graph + transactions | **0.00** | **0.00** | **0.0** | 17.8 |

**Read honestly:** the graph removes harm, not time. Isolated agents break connections whenever they
go strict, and report 2 tasks "done" in every run while those connections still negotiate X25519.
B and C never do. B wastes work on duplicates because nothing stops two agents picking the same task;
C's claims remove that. But C reaches zero exposure **later** than A: one agent works both halves of a
coupled pair in sequence, while A never waits for its peers.

<details>
<summary>All settings, figures and the reality check</summary>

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
![broken connections over time](results/figures/broken_over_time.png)
![exposure remaining](results/figures/exposure_remaining.png)
![degree vs counterfactual](results/figures/degree_vs_counterfactual.png)

**Reality check:** `make verify-handshake` ran 20 real handshakes (OpenSSL 4.0.3, `s_server`/`s_client`
with each side's measured group list): **20/20 agree with the model**, including every
"post-quantum-only client vs classical server → handshake failure". Full data:
[`results/experiment.json`](results/experiment.json), [`results/handshakes.json`](results/handshakes.json).
</details>

---

## What's measured, what's assumed

Every number Mosca prints carries a tag: `[measured]`, `[computed]` or `[assumed]`. We never present an
assumption as a measurement.

<details>
<summary>Provenance of every input</summary>

| Number | Provenance | Source |
|---|---|---|
| Services, connections, protocols | measured | compose files, `.env`, Envoy template (`file:line` on every edge) |
| "24 of 24 hops plaintext as shipped" | measured | no TLS config on any client; Kafka `PLAINTEXT`; Postgres `sslmode=disable` |
| Runtime and TLS library per service | measured (payment's Node 24 minor: computed; shipping's rustls: assumed) | Dockerfile final stage + `data/pqc_support.yaml` |
| Post-quantum groups per library, defaults, overrides | measured (cited) | release notes / source at tag / package index; all rows `verified: true` |
| Negotiated group, fallback, broken | computed | `model/negotiate.py`; checked 20/20 against real OpenSSL |
| Which data flows over which hop | measured (proto fields, entity classes) / assumed (browser hops) | `pb/demo.proto`, `Entities.cs` |
| TLS 1.3 on every hop | **assumed** | the `native-tls` scenario |
| x per data asset | **assumed** | `data/assumptions.yaml` |
| Effort per task kind, vendor wait | **assumed** | `data/assumptions.yaml` |
| y, exposure, Q3 ranking, waves | computed | `queries/exposure.cypher`, `src/mosca/analysis/` |
| z (quantum computer arrival) | **assumed**, a user parameter (2030 / 2033 / 2035) | never a NIST date |
| NIST deadlines | measured | NIST IR 8547 final (Oct 2026) |
| Crypto assets (certificates, keys) | measured | `cbomkit-theia` CBOMs of the repo + all 18 base images |

Crypto model in short: confidentiality (key exchange, harvest-now-decrypt-later) is what's ranked;
authenticity (signatures) is inventoried separately and never mixed in. Details:
[`docs/CRYPTO_MODEL.md`](docs/CRYPTO_MODEL.md).
</details>

---

## Repository map

| Path | What's there |
|---|---|
| [`store/mosca.rl`](store) | **The graph.** `make demo` reads it; it only changes on `make rebuild`. |
| [`src/mosca/`](src/mosca) | The product: ingest, negotiation model, broker, analysis, CLI, MCP server, explorer export |
| [`queries/`](queries) | Every Cypher query the product runs |
| [`data/`](data) | Vendored OpenTelemetry Demo subset (pinned, see [`SOURCES.md`](data/SOURCES.md)), CBOMs, the cited capability matrix, assumptions |
| [`explorer/`](explorer) | `index.html` (generated, committed) and `template.html` (its source) |
| [`experiments/`](experiments) | The A/B/C agent experiment |
| [`results/`](results) | Demo output, experiment data, handshake evidence, figures |
| [`tests/`](tests) | 38 tests: model, exposure, determinism, store untouched, explorer and video in sync with the store |
| [`video/`](video) | The demo video as code: a scripted screen recording of the explorer plus animated scenes ([`SCRIPT.md`](video/SCRIPT.md)) |
| [`docs/`](docs) | [`CRYPTO_MODEL.md`](docs/CRYPTO_MODEL.md) and [`DECISIONS.md`](docs/DECISIONS.md), a dated log of every design decision and surprise |

---

## Limitations

- The post-quantum analysis is a **scenario**: TLS 1.3 on every hop through each runtime's own stack.
  As shipped, the demo's 24 internal hops are plaintext, and `make demo` says so first.
- One TLS library per service; app-level group overrides only where measured (Envoy, PostgreSQL).
- Efforts and x are assumptions. The top-3 ranking is stable under ×0.5 / ×1.5 efforts, but the
  absolute years are not forecasts.
- The handshake check uses OpenSSL to emulate each side's group list, not each service's own TLS stack.
- The experiment's agents are rule-based; the effect sizes are specific to this system.
- The explorer is a snapshot of the committed store, not a live query interface (use `./mosca query`
  or `make serve` for ad-hoc Cypher).
- Ingestion currently reads this system's layout (its compose files, `.env`, Envoy template, Dockerfiles
  and proto files). Pointing Mosca at another compose-based system is the next step, not done yet.
- Not yet done: a `cbom-to-graph` Relate extension, and a security-engineer review of the crypto model.

## Credits, licences and AI use

| Reused | Licence |
|---|---|
| OpenTelemetry Demo (vendored subset, pinned commit) | Apache-2.0 |
| cbomkit-theia (used as a tool; outputs committed) | Apache-2.0 |
| relate-db, mcp, typer, PyYAML, matplotlib, pytest | see each package |
| puppeteer-core, ffmpeg-static (video rendering only, `video/package.json`) | Apache-2.0 / GPL-3.0-or-later |
| kokoro-onnx + Kokoro-82M weights (video voice-over only) | MIT / Apache-2.0 |

**AI use:** Claude Code (Anthropic) wrote most of the code, queries, tests and docs under human
direction, and Claude was used for planning. Capability facts were checked against official sources,
not taken from model memory. **No LLM is in the product's core path:** `make demo`, the tests, the
experiment agents (rule-based) and the MCP server run without any model or API key. The demo video was
also made with Claude Code: the animation, the script that drives the explorer for the screen
recording, the narration and the renderer. The voice-over is synthetic (Kokoro-82M, run locally). No
generative video, image or music model was used; every frame is drawn by the repo's own code or is a
recording of the explorer.

Apache-2.0 · Built for the Relate by Neo4j Hackathon · Topics: `relate`, `relate-neo4j-hackathon`
