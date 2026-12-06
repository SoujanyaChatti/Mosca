# Mosca — Product Requirements Document (build spec for Claude Code)

> **One line:** Mosca is a context graph, built on Relate, that shows which data quantum computers will read first, why, and in what order to fix it — and makes coding agents consult the graph before they touch cryptography.

**Targets:** (1) Win the Relate by Neo4j Hackathon (deadline **Dec 11, 2026, 6:00 PM PST = Dec 12, 07:30 IST**; we submit by **Dec 11, 20:00 IST**). (2) Produce results good enough for a NODES AI 2027 talk proposal (CFP closes **Dec 19, 2026**).

**Read order for Claude Code:** §0 → §1 → §4 → §5 → §6 → §13. Then build milestone by milestone (§13). Do not start a milestone until the previous gate passes.

---

## 0. Verified Relate facts (tested 2026-12-05 on `relate-db==1.5.0`)

These were run, not assumed. Build on them. If anything below stops being true, stop and record it in `docs/DECISIONS.md`.

| Fact | Consequence for Mosca |
|---|---|
| Python package is **`relate-db`** (`pip install relate-db`), imported as `import relate`. API is DB-API 2.0 style: `conn = relate.connect(path)`, `conn.execute(cypher, params).fetchall()` returns list of dicts. `paramstyle = named` (`$name` in Cypher). | Pin `relate-db==1.5.0`. |
| `relate.connect("store/mosca.rl")` creates a **single-file store** (persists, reopens cleanly). `":memory:"` also works. | Commit `store/mosca.rl` to the repo (hackathon requirement: inspectable persistent store). |
| `autocommit` defaults to `True`. Setting `conn.autocommit = False` gives explicit transactions; `conn.commit()` / `conn.rollback()` work, including multi-statement rollback. | Atomic pair-claims and what-if analysis via rollback. |
| **Only one writer connection per store at a time** — a second `connect()` on the same file raises `OperationalError: storage locked`, even in the same process. A `read_only=True` open is *also* refused while a writer holds it. | **All access goes through one broker process that owns the only connection** (§5.4). Never open a second connection to a store that's open. |
| Connections are **thread-affine** (`threadsafety = 1`): using a connection from another thread raises `ProgrammingError`. | Broker is single-threaded (asyncio) or uses one dedicated DB thread with a queue. |
| Supported and working: `UNWIND $rows … MERGE`, variable-length `-[:R*1..3]->`, quantified paths `-[:R]->+`, `shortestPath(...)`, GQL `SHORTEST 1`, `reduce()`, list comprehensions, `collect()[0..2]`, `CREATE CONSTRAINT … IS UNIQUE` (enforced, raises `IntegrityError`), `CREATE INDEX`, `EXPLAIN`. | Critical-path and exposure queries run in pure Cypher (verified example in §6.3). |
| `relate.connect(database, namespace='neo4j', read_only=False, preview=None)` | Use `read_only=True` for judge exploration when nothing else is open. |
| Docs (not yet tested here): CLI via `curl -sSfL https://relatedb.ai/install.sh \| bash`; `relate -d <store> "<cypher>"`, `relate --json`, `relate query -d <store>` (shell); `relate serve --mcp stdio --database ./graph.rl --read-only`; `relate extension init <name> --lang py`, `relate extension install <name> --from <dir>`, `relate run <name> … -d <store>`; WASM via `npm install @relate/relate-wasm` (OPFS storage). Agent docs: `https://relatedb.ai/llms.txt`, `https://relatedb.ai/skill.md`. | Verify each in the M1 spikes before depending on it. |

---

## 1. Why Mosca wins (the argument every artifact must make)

**Thesis:** Post-quantum migration is a graph problem. The risk lives *between* systems, not inside them. Every existing tool scans one repo and produces a list.

Three facts only exist in relationships:
1. **Connections are two-sided.** A TLS 1.3 connection gets post-quantum key exchange only if client and server share a PQ-capable group. If not, it **silently falls back** to classical — the service looks upgraded, its traffic is still harvestable.
2. **Hops chain.** A TLS-terminating proxy splits one logical call into two connections; data is only as safe as its weakest hop.
3. **Exposure travels with data.** Long-lived secrets are exposed on every hop they cross. NIST migrates key establishment first because of *harvest now, decrypt later* (HNDL).

**The new contribution:** Mosca's inequality says data is at risk if **x + y > z** (x = years the data must stay secret, y = years to migrate, z = years until a cryptographically relevant quantum computer, CRQC). Everyone plugs in **one guessed y for the whole company**. Mosca **computes y per data asset from the graph**: the longest prerequisite chain of upgrades that must finish before every hop carrying that data is PQ-safe.

**The proof:** a seeded, reproducible experiment where migration agents work **(A) without the graph, (B) reading the graph, (C) reading it and claiming work in transactions** — measuring broken connections, false "done" reports, and remaining exposure.

### Judging criteria → how we score
| Criterion (pts) | How Mosca earns it |
|---|---|
| Relate + connected context, easy to run (30) | Relate is the system of record and the coordination layer: reified connections, variable-length exposure paths, transactional claims, rollback-based what-if, MCP. `make demo` on a committed `.rl` file, no keys. Official CLI can inspect the store. |
| Functionality and completeness (25) | Four questions + experiment, all runnable, tested in CI. |
| Usefulness (20) | NIST IR 8547 (final, Oct 27, 2026) deprecates RSA/ECC at all approved strengths after 2030, disallows after 2035. Every security team needs a migration order. |
| Docs and reproducibility (15) | Their README template, filled exactly; CI badge running the README commands on a clean runner. |
| Creativity (10) | Graph-computed y; counterfactual "which single upgrade removes most exposure"; graph-gated agents with measured effect. |

---

## 2. Users and jobs

- **Primary — security/platform engineer** owning PQC migration: "Tell me what's exposed now, why, and the order to fix it, with evidence I can show an auditor."
- **Secondary — coding agents** (Claude Code, Cursor) doing migration work: "Before I change this service's TLS, who are my peers, and is it safe to change now?"
- **Tertiary — the judge:** "Clone, run one command, see something true and surprising in under 2 minutes."

---

## 3. Scope

### MUST (the submittable product — finish by end of M3)
- M-1 Graph built from **real** inputs: a real microservice system's service map + each service's real TLS stack derived from its Dockerfiles + CycloneDX CBOM scan results.
- M-2 **Q1 Exposure:** data assets ranked by Mosca exposure, y computed from the graph, each with its explaining path.
- M-3 **Q2 Silent fallback:** connections where an endpoint is PQ-capable but the pair negotiates classical.
- M-4 **Q3 Best single upgrade:** counterfactual ranking via transaction + rollback, compared against naive degree ranking.
- M-5 **Broker** owning the sole Relate connection; every write tool is one explicit transaction; **atomic pair-claim**.
- M-6 **MCP server** exposing domain tools (§5.5).
- M-7 `make demo`: Python 3.11+ only, no API keys, < 60 s, prints Q1–Q3 answers.
- M-8 README following the hackathon template; repo tagged `relate` and `relate-neo4j-hackathon`.

### SHOULD (M4–M5)
- S-1 **Experiment** A/B/C, 30 seeded trials per condition, figures + JSON.
- S-2 **Q4 Migration waves** respecting prerequisites and coupled pairs, checked against NIST dates.
- S-3 **Real handshake verification** with OpenSSL ≥ 3.5 `s_server`/`s_client` for a sample of pairs.
- S-4 `cbom-to-graph` packaged as a **Relate extension**.
- S-5 CI (GitHub Actions) running `make demo` and tests on a clean Ubuntu runner.

### COULD (only if all above are green)
- C-1 Browser explorer (Relate WASM, or static fallback) on GitHub Pages.
- C-2 Authenticity exposure (long-lived signing keys / certs outliving z).
- C-3 LLM agent participating via MCP in the experiment.

### WON'T
- No dashboard beyond one explorer page. No more than ~20 services. No prediction of CRQC dates (z is a user parameter). No LLM in any core path. No user accounts, no server deployment. No vector search unless it does a real job (it doesn't here).

**Cut order if behind:** C-* → S-4 → S-2 → S-3 → C-2. **Never cut:** M-1…M-8, S-1 (at least A vs C), README, video.

---

## 4. Data (real first, assumptions labeled)

### 4.1 Provenance labels — mandatory everywhere
Every node and relationship carries `prov ∈ {measured, computed, assumed}` and, where applicable, `source` (file path + line, URL, or command).
- **measured:** from repo files, scanner output, or a real handshake.
- **computed:** derived by a Mosca query from measured + assumed inputs.
- **assumed:** scenario parameters in `data/assumptions.yaml` (editable, shown in UI and README).
The README must contain a table listing which headline numbers are measured vs assumed.

### 4.2 Target system
**OpenTelemetry Demo** (`open-telemetry/opentelemetry-demo`, Apache-2.0): a real polyglot e-commerce system (~15 services across Go, Java, .NET, C++, Ruby, TypeScript/Node, PHP, Python, Rust, Kotlin, Elixir, plus Envoy, Kafka, Valkey, Postgres). Polyglot is the point: each runtime's TLS stack has different PQ support.
- Vendor a **pinned commit** under `data/raw/otel-demo/` (only the files we parse: Dockerfiles, compose file, `.env`, protos if needed). Record the commit SHA in `data/SOURCES.md`.
- **Fallback** if parsing proves impractical by end of M1: Google `microservices-demo` (Online Boutique). Decide at the M1 gate, not later.

### 4.3 Inputs and how each is derived
| Input | Derivation | prov |
|---|---|---|
| Services, connections (client → server, protocol) | Parse compose file + `.env` address variables (e.g. `*_ADDR`) and documented architecture. Each edge cites the env var / file line. | measured |
| Runtime + version per service | Parse each Dockerfile's `FROM` lines (build and final stage; final stage decides the runtime TLS). | measured |
| TLS library + version | Runtime's own stack (Go `crypto/tls`, rustls, JSSE, BoringSSL in Envoy) or the **base image's system OpenSSL** (look up the OS release's OpenSSL version; cite the distro package page). | measured / computed |
| PQ group support per library version | `data/pqc_support.yaml`: one row per (library, min_version) → supported groups, default keyshares, **source URL**, `verified: true/false`. Claude Code must verify each row from official release notes; unverified rows are excluded from headline numbers and flagged. | measured (cited) |
| Crypto assets in code | Run a CycloneDX CBOM scanner over the vendored repos (try in order: IBM `cbomkit-theia`, IBM `sonar-cryptography`, `oqs-scanner`; use the first that yields valid CycloneDX ≥ 1.6). Commit raw CBOMs to `data/raw/cbom/`. The importer accepts any CycloneDX CBOM. | measured |
| Data assets + retention x | `data/assumptions.yaml`: e.g. payment card data, customer PII (email/address), order/financial records, session tokens (x ≈ 0 — must rank "not at risk"). | assumed |
| Upgrade tasks + effort | Generated from capability gaps (e.g. "base image bookworm → trixie: OpenSSL 3.0 → 3.5", "Go 1.22 → 1.24", "runtime has no hybrid TLS yet: vendor-blocked"). Effort years per task *kind* in `assumptions.yaml`. | computed + assumed |
| z (CRQC arrival) | User parameter with presets 2030 / 2033 / 2035 (default 2033). **Never** conflate z with NIST deprecation dates. | assumed |

**Candidate rows for `pqc_support.yaml` — verify each before use, do not trust this list:**
Go `crypto/tls` ≥ 1.24 (X25519MLKEM768 on by default) · OpenSSL ≥ 3.5 (ML-KEM hybrid groups incl. X25519MLKEM768) · BoringSSL (X25519MLKEM768) · rustls (X25519MLKEM768 — check which version made it default) · JDK JSSE (ML-KEM API exists since JDK 24; check whether hybrid TLS key exchange has shipped) · Node.js (follows its bundled OpenSSL — check version per Node release) · .NET on Linux (follows system OpenSSL) · Erlang/OTP `ssl` (check) · Ruby/PHP/Python/C++/nginx (follow linked system OpenSSL).

### 4.4 Scenario layer (be honest about it)
The OpenTelemetry Demo's internal calls are largely plaintext. Report this as a **measured finding** in one line ("As shipped, N of M internal hops are unencrypted — fix first; outside PQC scope"). Then analyse the **`native-tls` scenario**: every hop uses TLS 1.3 via the service's own runtime TLS stack. Store this scenario as clearly labeled data (`prov: assumed`, `scenario: native-tls`). The UI and README must say this.

---

## 5. Architecture

### 5.1 Stack
Python 3.11+, `relate-db==1.5.0`, `pyyaml`, `typer` (CLI), `mcp` (official Python MCP SDK, FastMCP), `matplotlib` (figures), `pytest`. Dependencies pinned in `pyproject.toml`; `requirements.lock` for judges. No other runtime deps without a note in `docs/DECISIONS.md`.

### 5.2 Repo layout
```
mosca/
  README.md                 # hackathon template, filled (§10)
  CLAUDE.md                 # working rules for Claude Code
  PRD.md                    # this file
  Makefile                  # demo, test, experiment, mcp, verify-handshake, rebuild
  pyproject.toml  requirements.lock  LICENSE (Apache-2.0)
  store/mosca.rl            # committed persistent Relate store (canonical graph)
  data/
    SOURCES.md              # every upstream source + commit SHA + license
    raw/otel-demo/          # vendored, pinned subset
    raw/cbom/               # scanner outputs (CycloneDX JSON)
    pqc_support.yaml        # capability matrix, each row cited
    assumptions.yaml        # x per data asset, effort per task kind, z presets, policy params
    scenario/native-tls.yaml
  queries/                  # every Cypher query used by the product, one per file, commented
    schema.cypher  exposure.cypher  fallback.cypher  critical_path.cypher
    degree_rank.cypher  waves.cypher  peers.cypher
  src/mosca/
    ingest/ services.py dockerfile.py capability.py cbom.py data_assets.py
    model/  negotiate.py  tasks.py          # pure functions, unit-tested
    graph/  broker.py  ops.py  schema.py    # the only code that touches Relate
    analysis/ exposure.py counterfactual.py waves.py
    agents/ policies.py simulator.py metrics.py
    verify/ handshake.py                    # OpenSSL s_server/s_client harness
    mcp_server.py  cli.py  report.py
  extensions/cbom-to-graph/  # Relate extension wrapper (S-4)
  experiments/ run.py config.yaml
  results/ experiment.json  figures/*.png  demo_output.txt
  explorer/ index.html       # C-1
  tests/ fixtures/  test_*.py
  docs/ DECISIONS.md  CRYPTO_MODEL.md  DEMO_SCRIPT.md  TALK.md
```

### 5.3 Pipeline
`mosca rebuild` = ingest raw → compute model → write a fresh `store/mosca.rl` (via a temp file, then atomic move). Deterministic: same inputs produce an identical graph (sorted inputs, stable ids). `make demo` does **not** rebuild; it reads the committed store, so judges get instant results. `make rebuild` exists for full reproducibility.

### 5.4 Broker (single writer, by design)
Relate allows one writer connection per store and connections are thread-affine (§0). So:
- `graph/broker.py` owns **the only** `relate.connect()` in the process, on one thread.
- All callers (CLI, MCP tools, simulator, analysis) call `ops.py` functions, which go through the broker.
- **Every write op = one explicit transaction:** `autocommit=False`, run statements, `commit()`; on any failed precondition, `rollback()` and return a structured refusal with the reason.
- **Read-only exploration op** (`cypher_read`): runs the query inside a transaction that is **always rolled back**, plus a keyword guard rejecting `CREATE|MERGE|SET|DELETE|REMOVE|DROP|DETACH|LOAD`.
- Experiments and what-ifs never touch the committed store: copy `store/mosca.rl` to a temp path per trial.
- Document this as a deliberate pattern in `docs/DECISIONS.md` and the README ("single-writer graph broker for multi-agent coordination") — it's a talk point, not a workaround.

### 5.5 MCP tools (same functions the simulator uses)
| Tool | Behavior |
|---|---|
| `exposure_report(z_year=2033, top=10)` | Q1 ranked list with x, y, exposure, explaining path, provenance mix. |
| `explain(asset_or_connection)` | The path(s) and upgrade chain behind a number, in plain words. |
| `peers(service)` | Connections touching a service, each side's capabilities, negotiated group. |
| `preflight(service, change)` | `GO` / `HOLD` / `COORDINATE` + path-based reason. `change ∈ {enable_hybrid, pq_strict, upgrade:<task_id>}`. `pq_strict` returns HOLD if any peer lacks a common PQ group. |
| `claim(task_ids, agent)` | Atomic: all tasks claimed or none (rollback). Coupled pairs must be claimed together. |
| `complete(task_id, agent, evidence)` | Marks done **only if** the post-change negotiation (computed, or verified by handshake when available) is PQ; otherwise refuses and records a `FalseDone` attempt. |
| `whatif(task_ids)` | Exposure delta inside a rolled-back transaction. |
| `next_best_upgrade(z_year)` | Q3. |
| `waves()` | Q4. |
| `cypher_read(query)` | Read-only exploration (§5.4). |
Run via `python -m mosca.mcp_server --store store/mosca.rl` (stdio). README shows `claude mcp add mosca -- python -m mosca.mcp_server --store store/mosca.rl` (verify the exact Claude Code syntax).

---

## 6. Graph model and queries

### 6.1 Schema (`queries/schema.cypher`)
Nodes (all carry `prov`, optional `source`, `scenario`):
- `Service {name!, language, image, os_release}`
- `Runtime {id!, name, version}` · `TlsLib {id!, name, version}` · `Group {name!, pq:bool, hybrid:bool, nist_status}`
- `Connection {id!, protocol, tls, terminates_at}` — **reified** (a node, not an edge) so it can carry state, be claimed, and be traversed by data flows.
- `DataAsset {name!, x_years}` · `CryptoAsset {id!, kind, algorithm, role, quantum_vulnerable, lifetime_years}` · `Cert {id!, key_alg, not_after}`
- `Task {id!, kind, effort_years, status, owner}` · `Agent {id!}` · `Evidence {id!, kind, negotiated_group, at}` · `FalseDone {id!, agent, task, at}`

Relationships:
`(Service)-[:RUNS]->(Runtime)-[:USES_TLS]->(TlsLib)`, `(TlsLib)-[:SUPPORTS {default:bool, source}]->(Group)`,
`(Connection)-[:CLIENT]->(Service)`, `(Connection)-[:SERVER]->(Service)`, `(Connection)-[:NEGOTIATES]->(Group)` (computed),
`(DataAsset)-[:FLOWS_OVER {hop:int}]->(Connection)`, `(Service)-[:USES_CRYPTO]->(CryptoAsset)`, `(Service)-[:PRESENTS]->(Cert)-[:ISSUED_BY]->(Cert)`,
`(Connection)-[:BLOCKED_BY]->(Task)` (computed), `(Task)-[:REQUIRES]->(Task)`, `(Task)-[:TARGETS]->(Service)`,
`(Task)-[:COUPLED_WITH]-(Task)` (both ends of one connection), `(Agent)-[:CLAIMED {at}]->(Task)`, `(Task)-[:EVIDENCED_BY]->(Evidence)`.
Uniqueness constraints on every `!` key (verified to be enforced).

### 6.2 Crypto model (write `docs/CRYPTO_MODEL.md`; a security reviewer must sign off by M5)
- **Confidentiality (key establishment) — the urgent axis (HNDL).** A connection is PQ-safe iff `tls = 1.3` **and** the negotiated group is PQ (hybrid like X25519MLKEM768, or pure ML-KEM). Hybrid counts as safe (secure if either component holds). TLS 1.2 is never PQ-safe in this model.
- **Negotiation** (`model/negotiate.py`, pure function): negotiated group = first group in the client's preference order that the server supports; if none → handshake failure (**broken**). `pq_strict` = only PQ groups offered/accepted.
- **Silent fallback:** at least one endpoint supports a PQ group, the pair still negotiates classical.
- **Unencrypted hop:** reported separately (worse today, not a PQC problem).
- **Authenticity:** signatures matter for *live* forgery only once a CRQC exists, **except** long-lived signing keys/certs whose trust outlives z (firmware, code signing, long-validity CAs) → separate column (C-2). Do not mix it into the confidentiality ranking.
- **Symmetric/hash:** out of scope; one note that AES-256 is the conservative choice.
- **NIST checks** (IR 8547 final, Oct 27, 2026, https://csrc.nist.gov/pubs/ir/8547/final): quantum-vulnerable public-key algorithms deprecated after 2030, disallowed after 2035; federal high-value assets need PQ key establishment by Dec 31, 2030 and PQ signatures by Dec 31, 2031. These are **deadline checks** on waves, separate from z.

### 6.3 Exposure (Q1) — the core computation
For data asset `d` and preset `z_year` (z = z_year − 2026):
1. `unsafe(d)` = connections in `d`'s flows that are not PQ-safe.
2. For each unsafe connection `c`: `y(c)` = max over `(c)-[:BLOCKED_BY]->(t)` of the **critical path** = max total `effort_years` along `t`'s `REQUIRES*` chain. Verified pattern:
```cypher
MATCH p=(t:Task {id:$id})-[:REQUIRES*0..]->(leaf) WHERE NOT (leaf)-[:REQUIRES]->()
RETURN [n IN nodes(p)|n.id] AS chain, reduce(s=0.0, n IN nodes(p) | s + n.effort_years) AS y
ORDER BY y DESC LIMIT 1
```
3. `y(d)` = max `y(c)` over `unsafe(d)`; `exposure(d) = x(d) + y(d) − z`. Positive = at risk now; the value is how many years of today's traffic is harvestable-and-decryptable. Output the hop and task chain that set `y(d)`.
4. Sensitivity: rerun with all efforts ×0.5 and ×1.5; report whether the top-3 ranking is stable (talk-grade rigor).
Cypher lives in `queries/exposure.cypher` and `queries/critical_path.cypher`; Python only orchestrates.

### 6.4 Q2 fallback, Q3 counterfactual, Q4 waves
- **Q2** `queries/fallback.cypher`: connections where an endpoint's lib supports a PQ group and `NEGOTIATES` is classical; output both sides' group lists and the missing capability.
- **Q3** `analysis/counterfactual.py`: for each candidate task (or minimal coupled set): begin txn → mark done → recompute negotiations for affected connections → sum positive exposure over all assets → **rollback**. Rank by exposure removed. Also compute **naive degree ranking** (`queries/degree_rank.cypher`: tasks unblocking the most connections). Report whether the top choices differ and by how much. Report honestly either way.
- **Q4** `queries/waves.cypher` + `analysis/waves.py`: layer tasks by `REQUIRES` depth, keep `COUPLED_WITH` tasks in the same wave, then flag waves that land after the NIST dates under the effort assumptions.

---

## 7. The experiment (S-1) — the centerpiece of the video and the talk

**Question:** Does giving migration agents a shared, transactional context graph reduce migration harm?

**Setup:** each trial copies `store/mosca.rl`; K = 4 rule-based agents; a **seeded deterministic interleaving scheduler** (not OS threads — reproducible); tasks take 2–5 steps (claim → work → complete), creating real race windows; run until all tasks are done or a step cap is reached. 30 seeds per condition.

**Conditions** (A must not be a strawman — define it as "a competent coding agent with full access to its own repo, no cross-service context"):
- **A — isolated:** picks tasks from its own services; enables hybrid; with probability `p_strict` (from `assumptions.yaml`, swept over {0, 0.1, 0.3, 0.5}) sets a strict PQ-only policy "to be safe"; declares done from local config.
- **B — graph-read:** calls `peers`/`preflight` before acting; never goes strict unless all peers are capable; declares done only if computed negotiation is PQ; **no claims**, so concurrent agents can collide on coupled pairs.
- **C — graph + transactions:** B plus atomic `claim` of coupled pairs and `complete` gated on the negotiation check.

**Metrics** (`agents/metrics.py`, per step and final): broken connections (no common group) peak and integral; **false-done** count (reported done, still classical); duplicate/conflicting work; positive exposure remaining after each step; steps to zero positive exposure. Report mean ± sd per condition and per `p_strict`.

**Reality anchor (S-3):** for a sample of pairs the simulator labels broken or fallback, run real OpenSSL ≥ 3.5 `s_server`/`s_client` with the corresponding `-groups` lists and record the actual negotiated group or failure (parse `Negotiated TLS1.3 group:` / `Server Temp Key:`). Store as `Evidence` nodes and in `results/handshakes.json`. Skip cleanly with a message if OpenSSL < 3.5.

**Outputs:** `results/experiment.json`; figures `results/figures/broken_over_time.png`, `false_done.png`, `exposure_remaining.png`, `degree_vs_counterfactual.png`. Whatever the result, report it truthfully.

---

## 8. CLI and Makefile (judge-facing contract)
| Command | Does | Must finish in |
|---|---|---|
| `make demo` | venv + install pinned deps + print Q1–Q3 (and Q4 if built) from the committed store, with provenance tags | < 60 s after install |
| `make test` | pytest | < 60 s |
| `make experiment` | 30 seeds × 3 conditions (× p_strict sweep) → results + figures | < 5 min |
| `make verify-handshake` | S-3 sample | < 2 min |
| `make mcp` | prints the exact `claude mcp add …` line and starts the server | — |
| `make rebuild` | full pipeline from raw data → new store | < 5 min |
`mosca` CLI (typer): `exposure --z 2033`, `fallback`, `best-upgrade`, `waves`, `explain <id>`, `whatif <task…>`, `experiment`, `rebuild`.
Output style: plain, aligned text; each number followed by its provenance tag, e.g. `y=3.5y [computed: gw→libssl→hsm]`.

---

## 9. Quality bar
- **Tests (pytest):** negotiation truth table (incl. strict vs classical-only = broken; one side PQ = fallback; TLS 1.2 = unsafe); proxy splitting a call into two hops; session-token asset ranks not-at-risk; exposure on a hand-built micro-graph with a known answer; atomic claim (one of two tasks unavailable → neither claimed); `cypher_read` rejects writes and leaves the store unchanged; experiment determinism (same seed → identical JSON); importer golden test on a fixture CBOM.
- **Determinism:** `make rebuild` twice → identical query outputs.
- **No secrets:** no keys, tokens or credentials in the repo; core path needs none.
- **Every Cypher query** used by the product lives in `queries/` with a header comment (purpose, inputs, outputs).
- **CI:** GitHub Actions on `ubuntu-latest` runs `make demo` and `make test`; README shows the badge.

---

## 10. README (follow the hackathon template exactly, then add sections)
```
# Mosca
Which of your data will quantum computers read first — and the order to fix it.

## Use case
## How it uses Relate
- Mode: single file (store/mosca.rl)
- Why this mode: one inspectable, git-committable artifact; judges open it directly; experiments copy it per trial.
- What the graph models: services, reified connections, TLS stacks and their PQ groups, data flows, crypto assets, upgrade tasks and their prerequisites, agent claims and evidence.
## Setup and run
## Where the data lives
```
Then: **60-second tour** (three commands and what you'll see) · Inspect with the official Relate CLI (`relate -d store/mosca.rl "…"`) · Connect your coding agent (MCP) · The experiment and results (figures inline) · What's measured vs assumed (table) · Crypto model summary + link · Single-writer broker pattern · Reused code and data (licenses) · **AI use disclosure** (required by the rules: Claude Code used to write code; Claude used for planning; no LLM in the product's core path) · Limitations.

---

## 11. Demo video (1:50, record at M6) — `docs/DEMO_SCRIPT.md`
1. **0:00–0:15 Hook:** "NIST just set the date: RSA and ECC are deprecated after 2030. Coding agents can patch a repo in minutes. But quantum risk lives between services."
2. **0:15–0:40 Silent fallback:** `mosca fallback` → "checkout says it's quantum-safe. It isn't." Show the two-sided path; optional real handshake output.
3. **0:40–1:05 Exposure:** `mosca exposure` → top asset, x + y − z, the hop and task chain that set y. "Not a guess — computed from the graph."
4. **1:05–1:25 Best upgrade:** counterfactual vs degree ranking; one sentence on why they differ.
5. **1:25–1:45 Agents:** Claude Code connected via MCP asks to make checkout PQ-strict → `HOLD` with path; then the experiment figure (A vs C).
6. **1:45–1:50 Close:** "Mosca. One Relate file. `make demo`."

---

## 12. Talk deliverable (after submission, by Dec 19)
`docs/TALK.md`: title *"Your coding agent can patch one repo. Quantum risk lives between them."*; abstract updated with real numbers from `results/`; three figures; the broker pattern; limitations. Track: Graph Memory & Agents.

---

## 13. Milestones and gates (today = Dec 5, IST)
| # | Date | Build | Gate (must pass to continue) |
|---|---|---|---|
| **M1** | Dec 5 | **Spikes, ≤ 3 h total:** install Relate CLI and test `-d`, `serve --mcp`, `extension init`; test `@relate/relate-wasm` opening or replaying a store; pick the CBOM scanner; check OpenSSL ≥ 3.5 availability. Repo skeleton, schema, broker, fixtures; vendor the OpenTelemetry Demo subset; parse services, connections and Dockerfiles into the store. | `store/mosca.rl` contains all services and connections with `measured` provenance; spike results written to `docs/DECISIONS.md`; target-system decision final. |
| **M2** | Dec 6 | `pqc_support.yaml` with cited, verified rows; negotiation model; CBOM ingest; tasks + `REQUIRES`; Q1 + Q2 with tests. | `mosca exposure` and `mosca fallback` print correct, explained results; tests green. |
| **M3** | Dec 7 | Q3 counterfactual + degree comparison; MCP server; `make demo`; README skeleton; push public repo with topics. | **Submittable product.** Clean-clone `make demo` works. Create the Devpost draft today. |
| **M4** | Dec 8 | Experiment A/B/C + metrics + figures; handshake verification. | `make experiment` produces JSON + figures deterministically. |
| **M5** | Dec 9 | Q4 waves; CI; extension packaging; crypto-model review by a security person; explorer only if all else is green. | CI badge green; `CRYPTO_MODEL.md` reviewed. |
| **M6** | Dec 10 | README final; demo script; record video; Devpost text with capability, tool and AI-use statements. | Video ≤ 2 min uploaded publicly; README reproduced on a second machine. |
| **M7** | Dec 11 | Buffer and polish only — no new features. Submit by **20:00 IST**. | Submitted; repo public, tagged; video link works logged-out. |

**Daily rule:** end every day with tests green, `make demo` working, and changes pushed.

---

## 14. Risks and responses
| Risk | Response |
|---|---|
| OpenTelemetry Demo parsing harder than expected | Decide the fallback at the M1 gate; don't drift. |
| Capability facts wrong | Every row cited and `verified`; unverified rows excluded from headlines; reviewer at M5. |
| Relate CLI / WASM / extension contract differs from docs | Python package is the verified core; others are additive. Record findings in `DECISIONS.md`. |
| Experiment shows little difference between B and C | Report it honestly; A vs C is the headline; analyse why. |
| Judge can't run it | No keys, Python only, committed store, CI on a clean runner, second-machine test at M6. |
| Overreach | Scope ladder in §3; gates in §13. |

---

## 15. Definition of done (submission)
- [ ] Public GitHub repo, Apache-2.0, topics `relate` + `relate-neo4j-hackathon`
- [ ] `store/mosca.rl` committed and openable by the Python package and the official CLI
- [ ] `make demo` and `make test` green on CI and on a second machine
- [ ] Q1–Q3 working with provenance; experiment results and figures committed
- [ ] README follows the template; measured-vs-assumed table; AI-use disclosure; reused-code disclosure
- [ ] Video ≤ 2 min, public, matches `DEMO_SCRIPT.md`
- [ ] Devpost description: use case, what connects to what, Relate capabilities used, third-party tools, AI tools