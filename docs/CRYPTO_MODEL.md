# Mosca crypto model

What Mosca computes, what it assumes, and where the model stops. Status: **pending review by a
security engineer (PRD M5)**.

## Two axes, never mixed

| Axis | Threat | In Mosca |
|---|---|---|
| **Confidentiality — key establishment** | *Harvest now, decrypt later* (HNDL): record TLS traffic today, break the key exchange once a cryptographically relevant quantum computer (CRQC) exists. | **The ranking.** Q1–Q4 and the experiment are all about this axis. |
| **Authenticity — signatures/certificates** | Live forgery, which needs a CRQC *at the time of the attack*. Long-lived trust (CAs, code signing) whose validity outlives z is the exception. | Inventory only: CBOM certificates with counts valid past 2030/2035 (`CryptoAsset.valid_after_2030/2035`). **Never mixed into the exposure ranking.** |

Symmetric ciphers and hashes are out of scope; AES-256 is the conservative choice
(NIST IR 8547 does not plan to replace approved symmetric algorithms).

## When is a hop PQ-safe?

A hop is **PQ-safe iff** it is encrypted, uses **TLS 1.3**, and the negotiated key-exchange
group is post-quantum:

- **Hybrid groups count as safe** (X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024):
  secure if either component holds. NIST indicated the 2035 disallowance is not aimed at
  hybrids that include an approved PQ algorithm.
- Pure ML-KEM groups (MLKEM512/768/1024) are safe.
- **TLS 1.2 is never PQ-safe** in this model.
- Unencrypted hops are reported separately ("plaintext"): worse today, but not a PQC problem.

## Negotiation (`src/mosca/model/negotiate.py`, pure, unit-tested)

Each endpoint has a **stack**: its library's supported groups and default group list (in
preference order), optionally replaced by an application-level list (measured: PostgreSQL
`ssl_groups`, Envoy `ecdh_curves`). Each service has a **policy**:

| policy | client offers / server accepts |
|---|---|
| `default` | the (possibly overridden) default list |
| `hybrid` | PQ groups the library supports, prepended to the default list |
| `pq_strict` | only PQ groups the library supports |

**Negotiated group = first group in the client's offer that the server accepts.** None in
common → handshake failure (**broken**).

**Silent fallback:** at least one endpoint's library supports a PQ group, yet the pair
negotiates a classical group. Mosca reports *which side* lacks PQ in its active list and
whether that side's library could do PQ (config fix) or not (upgrade needed).

### Validation

`make verify-handshake` runs real `openssl s_server` / `s_client` (OpenSSL ≥ 3.5) with each
sampled side's measured group list. On 2026-12-05 with OpenSSL 4.0.3: **20/20 agree**,
including every "client goes PQ-only against a classical server → handshake failure" case.
Limits: OpenSSL stands in for each service's own stack (JSSE, Go, BoringSSL, rustls), so this
validates the negotiation rule over the lists, not each implementation. HelloRetryRequest
paths where server preference could win are not exhaustively covered.

## Exposure (Mosca's inequality, computed per asset)

For data asset *d* with secrecy lifetime *x* and CRQC arrival *z* (= z_year − 2026, a user
parameter with presets 2030 / 2033 / 2035):

1. unsafe(d) = connections in d's flows that are not PQ-safe;
2. y(c) = longest remaining prerequisite chain (sum of `effort_years`) behind any task that
   blocks c — Cypher in `queries/exposure.cypher`;
3. **y(d) = max y(c) over unsafe(d); exposure(d) = x + y − z** (positive = at risk now).
   If unsafe(d) is empty the asset is reported as not exposed.

Sensitivity: every effort ×0.5 and ×1.5; Mosca reports whether the top-3 ranking changes.

**z is never a NIST date.** NIST IR 8547 (final, October 2026) dates are separate *deadline
checks* on migration waves: quantum-vulnerable public-key algorithms are deprecated after
2030 and disallowed after 2035; federal high-value systems need PQ key establishment by
2030-12-31 and PQ signatures by 2031-12-31.

## Known simplifications

- One TLS library per service (real exception: accounting's Kafka client is librdkafka).
- Apps use library defaults unless an override is measured.
- Upgrade efforts are assumptions per task kind, not estimates for this codebase.
- Data flows come from proto fields and entity classes (measured) or the browser path
  (assumed); field-level confidentiality inside a message is not modelled.
- The scenario assumes TLS 1.3 everywhere; the demo as shipped is plaintext.
