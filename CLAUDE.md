# CLAUDE.md — working rules for building Mosca

The full spec is in `PRD.md`. Read §0, §1, §4–§6 and §13 before writing code. Build milestone by milestone; never start a milestone before the previous gate passes.

## Mission
Win the Relate by Neo4j Hackathon (submit by Dec 11, 20:00 IST). Judges are Neo4j/Relate engineers who will clone and run the repo. 70 of 100 points reward Relate working, completeness and reproducibility. Polish what exists before adding anything new.

## Hard rules
1. **Relate access goes through `src/mosca/graph/broker.py` only.** Relate allows one writer connection per store, refuses even read-only opens while a writer holds it, and connections are thread-affine. Never call `relate.connect()` anywhere else. Never open the committed store from two places.
2. **Every write is one explicit transaction** (`autocommit=False` → `commit()`; on any failed precondition `rollback()` and return a structured refusal).
3. **Every Cypher query used by the product lives in `queries/`**, one purpose per file, with a header comment. Python orchestrates; the graph computes.
4. **Provenance on everything:** each node/relationship gets `prov ∈ {measured, computed, assumed}` and a `source` when it has one. Never present an assumed number as measured.
5. **Never invent capability facts.** Each `data/pqc_support.yaml` row needs an official source URL and `verified: true`. If you can't verify it, mark it `verified: false` and exclude it from headline numbers.
6. **No LLM, no API key in the core path.** `make demo` needs Python 3.11+ only.
7. **Experiments and what-ifs never mutate `store/mosca.rl`.** Copy it to a temp path per trial.
8. **Determinism:** seeded randomness, sorted inputs, stable ids. Same seed → identical output.
9. **Crypto correctness:** keep confidentiality (key establishment, HNDL) separate from authenticity (signatures). Hybrid groups count as PQ-safe. TLS 1.2 is never PQ-safe. z (CRQC arrival) is a user parameter and is never the same thing as NIST deadlines. See `docs/CRYPTO_MODEL.md`.
10. **No secrets** in the repo, ever.

## Every change
- Write or update the test first for any query or model function (negotiation, exposure, claims).
- Keep `make demo` and `make test` green. End each day with both green and changes pushed.
- Record any decision, surprise or deviation from `PRD.md` in `docs/DECISIONS.md` (date, decision, why).
- Ask before adding a dependency not listed in PRD §5.1.

## Scope discipline
- MUST items first (PRD §3). Cut order if behind: COULD → extension packaging → waves → handshake verification → authenticity metric.
- Never cut: the four core items (real-data graph, Q1 exposure, Q2 fallback, Q3 counterfactual), broker + atomic claims, MCP, `make demo`, the A-vs-C experiment, README, video.
- Report experiment results truthfully, including weak or negative ones.

## Output style
CLI output is plain aligned text. Every number is followed by its provenance tag, e.g. `y=3.5y [computed: gw→libssl→hsm]`.