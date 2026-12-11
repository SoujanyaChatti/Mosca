# Decisions, surprises and deviations

Newest last. Each entry: date, decision, why.

## 2026-12-05 — M1 spikes

**Relate facts re-verified on `relate-db==1.5.0`.** All of PRD §0 held: DB-API style, `$name` params,
single-file `.rl` stores, explicit transactions with multi-statement rollback, a second
`connect()` (even `read_only=True`) refused with `OperationalError: storage locked` while a
writer is open, `threadsafety = 1`. Also verified the exact constructs Mosca uses:
`UNWIND … MERGE`, `SET n += map`, `-[:R*0..]->` with `reduce()` over `nodes(p)`, `CASE` inside
`reduce`, map literals inside `collect()` after `ORDER BY`, `EXISTS { }` subqueries,
`$param IS NULL` with list params, undirected `MERGE (a)-[:R]-(b)`, uniqueness constraints
raising `IntegrityError`.

**Relate CLI not installed in this session.** The install path is `curl … | bash`, which
modifies the user's machine; it was left for the user to run. The `.rl` store is the
standard single-file bundle, so `relate -d store/mosca.rl "…"` / `relate --read-only` should
open it, but **that is not yet verified** — README marks it as such. Same for
`relate extension init` (S-4 extension packaging), which needs the CLI. S-4 is first in the
PRD cut order; it is deferred, not built.

**WASM explorer (C-1) not attempted.** COULD item.

**Target system: OpenTelemetry Demo, final.** Pinned commit
`2f1422df0fc348e9302fc3a196af4df9244e60e7` (2026-12-04). Parsing was straightforward:
compose + `.env` + Envoy template give 18 in-scope services and 24 connections, each cited
to file:line. No fallback to Online Boutique needed.

**Scope of services.** Excluded the telemetry and control plane (otel-collector, jaeger,
grafana, prometheus, opensearch, flagd, flagd-ui, image-provider, telemetry-docs, the LLM
agent/chatbot/mcp services): no business data flows over them. Kafka, accounting and
fraud-detection come from `compose.full.yaml` and are included because order data flows
through them.

**Measured finding: every internal hop is plaintext as shipped.** gRPC/HTTP clients have no TLS
credentials, Kafka listeners are `PLAINTEXT` (security protocol unset), Postgres uses
`sslmode=disable`, Envoy has no `transport_socket`. Reported as a one-line finding; the PQC
analysis runs on the labelled `native-tls` scenario (PRD §4.4).

**CBOM scanner: IBM/PQCA `cbomkit-theia` v1.1.x, built from source** (no release binaries;
Docker daemon not running). It scans directories and pulls OCI images directly from
registries. Docker Hub returned 401 because of stale credentials in the user's
`~/.docker/config.json`; scanned anonymously with an empty `DOCKER_CONFIG` instead (user
config untouched). Output is CycloneDX 1.7. Note cbomkit-theia does *not* scan source code;
it finds certificates, keys, secrets, `java.security` and `openssl.cnf` in images. The repo
scan found only placeholder-API-key locations (no values). The image scans are what carry
signal (CA bundles: RSA/ECDSA certs, i.e. the authenticity side).

**CBOM aggregation.** Raw image CBOMs have ~46k components (each CA cert appears via several
hash-named paths). The importer aggregates per (service, kind, algorithm, directory) with
counts, latest expiry, and counts valid past 2030/2035. Key material (`value`) is never copied
into the graph. Raw CBOMs are committed gzipped (34 MB → 5 MB); the importer reads `.gz`.

**OpenSSL 4.0.3 available locally** (Homebrew), so S-3 handshake verification runs here.

## 2026-12-05 — capability verification

Every `data/pqc_support.yaml` row was checked against an official source fetched today
(release notes, source code at a tag, distro package index). Highlights:

- Go 1.24 made X25519MLKEM768 default; 1.26 added SecP256r1MLKEM768/SecP384r1MLKEM1024 as
  default; Go 1.27.4 `defaults.go` confirms the order.
- OpenSSL 3.5 default group list (`TLS_DEFAULT_GROUP_LIST` in `ssl/t1_lib.c`) prefers
  X25519MLKEM768; 3.0 has no ML-KEM.
- **JEP 527 (hybrid TLS 1.3 key exchange) shipped in JDK 27 (GA 2026-09-15)**, default on.
  So JDK 17/24/25 services are not vendor-blocked: the fix is a JDK 27 upgrade.
- **The official `apache/kafka:4.4.0` image runs Temurin 25** (no JEP 527), so Kafka needs an
  image on JRE 27+ — modelled as a shared `vendor_wait` (assumed) followed by an image rebuild.
- **Envoy's default `ecdh_curves` are X25519, P-256** (Envoy docs). PQ support with BoringSSL
  is cited from HashiCorp's Consul docs, not Envoy's own changelog — noted in the row.
- **PostgreSQL 18 and 19 default `ssl_groups` = `X25519:prime256v1`** — an app-level override
  that hides OpenSSL 3.5's PQ default. The most surprising silent fallback in the system.
- Distro OpenSSL: Debian 12 3.0.20, Debian 13 3.5.9, Alpine 3.22/3.24 3.5.10, Ubuntu 26.04
  3.5.5 (`mcr.microsoft.com/dotnet/aspnet:11.0.0` is Ubuntu 26.04). Node 24 bundles OpenSSL
  3.5 since v24.5.0; Node 26.13.1 bundles 3.5.9. Alpine's `grpc-cpp` builds with
  `gRPC_SSL_PROVIDER=package` (system OpenSSL).
- NIST IR 8547 is final (October 2026); dates read from the PDF itself.

All rows ended `verified: true`. One soft spot remains (Envoy PQ support is second-hand); it
does not change a headline number because Envoy's *default* list (official) decides the
negotiation, and the fix (`cfg:frontend-proxy`) removes 0.0 exposure either way.

## 2026-12-05 — modelling decisions

**One TLS library per service.** A service's runtime decides its TLS stack. Real exceptions
exist (accounting talks to Kafka through librdkafka's own OpenSSL); modelling per-connection
client libraries is future work. Documented in `docs/CRYPTO_MODEL.md`.

**Application overrides are only modelled where measured** (Envoy `ecdh_curves`, PostgreSQL
`ssl_groups`). Every other app is assumed to use its library defaults.

**Rust/shipping.** The shipping service compiles no TLS (awc without TLS features). The
native-tls scenario assumes it adopts rustls with the default aws-lc-rs provider; the
runtime row is `prov: assumed`.

**Task derivation.** Per endpoint whose active group list has no PQ group:
capable-but-overridden → `cfg:` (config_change); OpenSSL 3.0 base image → `upg:` (bookworm→trixie);
JSSE < 27 → `upg:` (JDK 27) requiring `tool:` (builder image pins the old JDK); Kafka → `upg:`
(image rebuild) requiring the shared `vendor:` wait. The terminal task of each chain
`BLOCKS` the connections where that side lacks PQ; when both sides block one connection the
two tasks are `COUPLED_WITH`. Efforts per kind are assumptions (`data/assumptions.yaml`).

**Exposure when an asset is fully PQ.** PRD §6.3 defines exposure over the unsafe hops. If an
asset has none, Mosca reports "none" (not `x − z`): past harvested traffic is out of scope;
the question is what *future* traffic stays harvestable. This makes Q3's "exposure removed"
mean "years of harvestable exposure taken off the table".

**Q3 candidates.** Each terminal task *with its undone prerequisites* (you cannot do a JDK
upgrade without its toolchain step), plus every coupled pair as one candidate. The degree
baseline counts connections a task unblocks. Result: degree picks `cfg:frontend-proxy`
(3 hops, removes 0.0y); counterfactual picks `upg:kafka` (removes 1.0y); the coupled pair
`upg:kafka + upg:fraud-detection` removes 3.25y.

**Negotiation rule.** Negotiated group = first in the client's preference order that the
server accepts (PRD §6.2). Real OpenSSL may answer with a HelloRetryRequest and server
preference in some mixes; the S-3 sample (20 handshakes, OpenSSL 4.0.3) agreed with the
model 20/20, but the sample does not cover every possible list order.

## 2026-12-05 — single-writer graph broker (a pattern, not a workaround)

Relate gives one writer per store and thread-affine connections. The MCP SDK (`mcp` 2.3.0,
where FastMCP is now `MCPServer`) runs sync tools on worker threads via `anyio.to_thread`.
So `graph/broker.py` owns the only `relate.connect()` in the process on one dedicated thread
and serialises every operation through a queue. Every write op is one explicit transaction;
a precondition failure raises `Refusal`, which rolls back and returns a structured reason.
`cypher_read` runs under a write-keyword guard inside an always-rolled-back transaction.
What-ifs and Q3 use the same broker with rollback. This is what makes multi-agent
coordination (atomic pair claims, gated completion) safe.

**MCP writes go to a session copy.** `python -m mosca.mcp_server --store store/mosca.rl` copies
the store to `store/mosca.session.rl` (gitignored) and serves that, so agent claims never
change what `make demo` shows. `--in-place` opts out; `--reset` recopies.

**Experiments never touch the committed store.** Each trial copies it to a temp dir.

**Handshake evidence.** `make verify-handshake` writes `results/handshakes.json`; `rebuild`
ingests it as `Evidence` nodes. The verify step itself never writes the store.

## 2026-12-05 — experiment design and result

A is "a competent coding agent with full repo access and no cross-service context": it
works its own services' chains in order, never touches others, notices outages it caused
and reverts strict after 3 steps. B reads the graph (priority = the graph's own Q3 order,
random among its top 2), gates strict on `preflight`, declares done only when the computed
negotiation is PQ, but has no claims. C adds atomic claims of coupled pairs and gated
`complete` in one transaction.

Result (30 seeds per cell): A files 2.0 false "done" reports every run and breaks
connections whenever `p_strict > 0`; B and C have zero of both; B duplicates ~11 tasks per
run; C has no duplicates **but reaches zero exposure later than A and B**, because one agent
works both halves of a coupled pair in sequence. Reported as is: the graph buys correctness,
not speed, in this system.

## 2026-12-05 — packaging

**Editable installs are flaky on this macOS setup** (the `.pth` file gets the `hidden` flag and
Python 3.11 skips it). The Makefile uses `PYTHONPATH=src` with deps from `requirements.lock`
instead of `pip install -e .`; pytest uses `pythonpath = ["src"]`.

## 2026-12-05 — handshake harness bug found and fixed

A later `make verify-handshake` reported 6/20 instead of 20/20. Cause: without `-quiet`,
`openssl s_server` reads its stdin and shuts down on EOF; under `make` stdin was empty, so the
server closed before the handshake (`Negotiated TLS1.3 group NID: 0`, `unexpected eof`). The
model was not at fault. Fix: give `s_server` an open stdin pipe. Re-run three times, including
with stdin at `/dev/null` (as on CI): 20/20 each time.

**All 18 services scanned.** The remaining base images (mcr, gcr distroless, ghcr valkey,
alpine) were scanned anonymously too: 19 CBOM files, 1,359 aggregated crypto-asset groups.

**Vendored credentials.** `data/raw/otel-demo/.env` contains the OpenTelemetry Demo's public
placeholder values (`POSTGRES_PASSWORD=changeit`, `astronomy_password`, an empty `API_KEY`).
They are upstream defaults for a local demo, not secrets, and Mosca never uses them. Kept so the
vendored files stay byte-identical to the pinned commit.

## 2026-12-06 — read paths open the store read-only

**Bug found:** `make demo` and `make verify-handshake` left `store/mosca.rl` modified (`git status`
dirty after a fresh clone). Cause, verified on copies: any **writer** `relate.connect()` rewrites the
`.rl` file on open/close even when nothing is committed; a `read_only=True` open leaves it
byte-identical. Every CLI command except `rebuild` only reads, so `cli._open`, the handshake sampler
and the experiment's priority pass now open the store `read_only=True`. Q3/`whatif` still work:
a read-only Relate connection accepts uncommitted writes inside a transaction, and the broker always
rolls them back; `Broker.write` refuses outright on a read-only broker. Side benefit, verified:
two processes can now hold read-only opens at once (e.g. a `relate` shell and `./mosca`).
Guarded by `tests/test_store_untouched.py` and a CI step (`git diff --exit-code store/` after
`make demo`).

**Bad input never produces a traceback.** `whatif` with an unknown task id and `query` with invalid
Cypher raised raw Python exceptions (opaque errors for MCP agents). Both now return structured
refusals (`unknown task …`, `query failed` + Relate's parser message) and exit 1 in the CLI.

## 2026-12-06 — explorer (C-1), static snapshot

Judges score how easily they can *explore* the project, and the terminal output does not show
the graph. `make explorer` writes `explorer/index.html`: one self-contained file (inline CSS/JS,
no CDN, works from `file://`) with the service graph, Q1–Q4 at each z preset, and every Q3
candidate's what-if result. Everything is exported through the broker with the same functions the
CLI uses (two new queries: `explorer_services.cypher`, `explorer_connections.cypher`); the browser
never recomputes a model number. The Relate WASM build was not used: a snapshot is reproducible and
needs nothing installed, and the PRD's static fallback was allowed. Output is deterministic (no
timestamps; the store path is repo-relative), and `tests/test_explorer.py` fails if the committed
page is stale. No new dependencies.

## 2026-12-06 — explorer redesign

The first version used a dark navy theme with amber accents and monospace chips, a common default
look. Redesigned around the subject's own picture: Mosca's timeline, with each data asset as a row
(y, then x, against z, overrun in red), set in a Swiss-timetable style: white or near-black, one
signal red for anything harvestable, Helvetica/Arial (no web fonts, so the page stays offline),
light and dark themes from `prefers-color-scheme`. The headline is computed from the snapshot (the
most-exposed asset at the selected z), and a what-if updates every view, with a visible
"Back to today" note so post-fix numbers are never mistaken for the baseline. The silent-fallback
section animates the real negotiation rule over measured group lists; it chooses the most striking
case by data (most PQ groups offered, carries data), currently checkout→kafka. Added
`queries/explorer_evidence.cypher` so the page cites the OpenSSL Evidence nodes in the store.
Checked in headless Chrome at 500/800/1440 px, light and dark: no JS errors, no horizontal overflow
outside the graph's own scroll box. Motion (marching dashes, handshake walk, bar transitions)
is off under `prefers-reduced-motion`.

## 2026-12-06 — Relate CLI verified

Installed the official CLI (v1.5.0) with the user's approval; the installer was read first (it
verifies an SSH signature on SHA256SUMS against a pinned key, checks the binary's hash, installs
only `~/.local/bin/relate`, and edits no shell profile). Verified on the committed store, which
stayed byte-identical throughout:
- `relate info`, the README one-shot query (17 rows), `relate query --read-only` shell.
- Read-only coexistence both ways: a `relate` read-only shell open while `./mosca` reads, and a
  Mosca read-only broker open while the CLI reads. A writer open by the CLI is refused
  (`storage locked`, exit 5) while any reader holds the store, so the README keeps `--read-only`.
- `relate serve --read-only`: MCP over stdio (`read_cypher`, `get_schema`; silent fallbacks = 10,
  matching Q2), HTTP Query API v2 and Bolt (official `neo4j` driver, installed in a scratch venv,
  not a project dependency); writes over Bolt are refused. Neo4j Browser itself was not exercised.
- **Surprise:** without `--auth`, `relate serve` generates a password and persists it beside the
  store (`store/mosca.rl.auth-token`). Added `store/*.auth-token` to `.gitignore`; `make serve`
  always passes a local-only `--auth neo4j:mosca-local` (loopback, read-only), which writes no file.
- The CLI sends anonymous usage metrics by default; all verification ran with `DO_NOT_TRACK=1`,
  and the README and CI do the same. CI now installs the CLI and checks the README command.

## 2026-12-06 — Demo video as code

The 2-minute video is generated, not edited by hand: `video/scenes.html` draws every frame as a
pure function of time from `video/data.js`, which `video/build_data.py` exports from the store
(read-only) and `results/`, the same way the explorer is built. `render.mjs` voices
`narration.json` with macOS `say`, times each scene to its measured clip (animation beats wait for
cue phrases), captures one headless-Chrome screenshot per frame and encodes with ffmpeg. Why: the
rules score Relate working as described, so the video shows the real numbers with their provenance
tags, and it can be re-rendered in five minutes whenever the graph changes. `tests/test_video.py`
keeps the committed data current and checks each spoken figure against it.
New tooling, isolated: `video/package.json` pins `puppeteer-core` (drives the installed Chrome)
and `ffmpeg-static`. They are not product dependencies; `make demo`/`make test` still need only
Python. The user granted full permission for this work. Disclosed in the README's AI section:
the voice is synthetic and the code was written by Claude Code; no generative media model was used.
Caveat for the user: the rules want the video to be the entrant's own work, so the disclosure must
go in the submission, and re-recording the narration in a team member's voice is the safer option.

## 2026-12-11 — Video voice: Kokoro instead of macOS `say`

The `say` voice sounded robotic (user feedback). Switched to Kokoro-82M, an open-weight neural TTS
model (Apache-2.0 weights, `kokoro-onnx` MIT), run locally by `video/tts.py`; voice `af_heart`
(rated highest in Kokoro's own voice grades), speed 1.08 to keep the cut under 2:00 (1:58.0).
Local rather than a cloud TTS so the script is not sent anywhere and no API key is needed. Its own
venv (`video/.tts`, `video/requirements-tts.txt`) and model files (`video/.models`, downloaded once)
are gitignored and outside the product. A human voice is still the better choice under the rules.

## 2026-12-11 — Video shows the real explorer, not only slides

User feedback: the video must demo the website, not just animated slides. 75 s of the 1:52 cut is
now a real-time screen recording of `explorer/index.html` (the committed, unmodified page) in
headless Chrome: `video/demo.mjs` moves a visible cursor and clicks the real controls (z preset,
timeline row → graph trace, Replay handshake, fallback picker, Fix first → what-if → headline
recomputes to 3.5 years), each action waiting for its narration cue. Chrome's screencast frames are
timestamped and resampled to 30 fps, then laid over the animation track at their slot. Injected only
as recording aids: the cursor, a "screen recording" chip (first 5 s) and the red wipe. Kept animated:
the opening hook, the agents/experiment section and the close, which the explorer does not show.
The recording runs in real time, so it is not frame-identical between renders (the animation is).
