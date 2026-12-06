# Talk proposal draft — NODES AI 2027 (CFP closes 2026-12-19)

**Title:** Your coding agent can patch one repo. Quantum risk lives between them.

**Track:** Graph Memory & Agents

**Abstract (draft — numbers from `results/`, regenerate before submitting):**
NIST IR 8547 (final, October 2026) deprecates RSA and elliptic-curve key exchange after
2030. Coding agents can upgrade a TLS library in minutes — but a TLS 1.3 connection is only
post-quantum if *both* ends agree, so per-repo fixes silently fall back to classical. We
built Mosca, a context graph on Relate that models a real 18-service polyglot system
(the OpenTelemetry Demo): services, reified connections, each runtime's TLS stack and its
cited post-quantum capabilities, data flows from proto fields, and upgrade tasks with
prerequisites. From the graph we compute Mosca's *y* (years to migrate) **per data asset**
instead of guessing one number for the company, rank upgrades by counterfactual exposure
removed (applied and rolled back inside a transaction) rather than by degree, and expose it
all to agents over MCP behind a single-writer broker with atomic pair claims. In 30 seeded
runs per condition, isolated agents filed two false "done" reports per run and broke
connections whenever they went PQ-only; graph-gated agents with transactional claims had
zero of both — at the cost of finishing later. Real OpenSSL handshakes agreed with the
negotiation model 20/20.

**Three figures:** `false_done.png`, `broken_over_time.png`, `degree_vs_counterfactual.png`.

**Outline (25 min):**
1. Harvest-now-decrypt-later and Mosca's inequality; why y is the unknown (3 min)
2. Why it is a graph problem: two-sided negotiation, proxies, data flows (4)
3. The model: reified connections, cited capability matrix, provenance on every number (5)
4. y as a longest-path query; counterfactual vs degree (5)
5. Agents: single-writer graph broker, preflight, atomic claims; the experiment (6)
6. Limitations and what's next (2)

**Limitations to state on stage:** scenario layer (the demo ships plaintext), one TLS
library per service, assumed efforts and x, OpenSSL as a stand-in for other stacks,
rule-based agents.
