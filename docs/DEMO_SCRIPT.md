# Demo video script (1:50)

Record in a terminal at ~110 columns, large font, plus `explorer/index.html` in a browser for the
visual beats (deep links below jump straight to each state). Everything shown is real output from
the committed store. Before recording: `make demo` once (warms the venv), and in Claude Code run
`claude mcp add mosca …` (the line `make mcp` prints).

| Time | Show | Say |
|---|---|---|
| **0:00–0:15** Hook | Title card: *Mosca*. Then `make demo` scrolling. | "NIST just set the date: RSA and elliptic-curve key exchange are deprecated after 2030. Coding agents can patch a repo in minutes. But quantum risk lives *between* services." |
| **0:15–0:40** Silent fallback | `./mosca fallback`, stop on `checkout->kafka` and `product-catalog->astronomy-db`. Optional: `make verify-handshake` line for `checkout->kafka`. | "Checkout is written in Go 1.27 — post-quantum by default. It isn't safe. Kafka's official image runs Java 25, so the pair falls back to X25519. And Postgres 19 runs OpenSSL 3.5, which is PQ by default — but Postgres's own `ssl_groups` default overrides it. Real OpenSSL handshakes agree with the model, 20 out of 20." |
| **0:40–1:05** Exposure | `./mosca exposure`, highlight the `customer-pii` row. | "Customer PII must stay secret ten years. Quantum arrives in 2033 in this scenario. y isn't a guess: the graph follows every hop the data crosses and the longest upgrade chain behind the worst one — accounting to Kafka, waiting on a Kafka image on Java 27. Ten plus two minus seven: five years of today's traffic is harvestable." |
| **1:05–1:25** Best upgrade | `./mosca best-upgrade`, then `results/figures/degree_vs_counterfactual.png`. | "Which single fix first? Counting connections says the Envoy proxy config. Mosca applies each upgrade inside a transaction, recomputes, and rolls back: the proxy fix removes zero exposure. Kafka removes the most — and Kafka plus fraud-detection together, as a coupled pair, three and a quarter years." |
| **1:25–1:45** Agents | Claude Code with the Mosca MCP server: *"Make checkout PQ-only."* → it calls `preflight(checkout, pq_strict)` → **HOLD** with the Kafka path. Then `results/figures/false_done.png` and `broken_over_time.png`. | "An agent connected to the graph checks first: HOLD — Kafka can't speak ML-KEM, strict mode would break orders. Across 30 seeded runs, isolated agents file two false 'done' reports every run and break connections; graph-gated agents with transactional claims: zero. It's slower — and we report that too." |
| **1:45–1:50** Close | `ls -la store/mosca.rl` and `make demo`. | "Mosca. One Relate file. `make demo`." |

## Explorer deep links for the visual beats
| Beat | Open |
|---|---|
| Hook | `explorer/index.html` first screen: the headline is the finding; click 2030 / 2033 / 2035 |
| Silent fallback | scroll to *Both sides look modern*: the handshake walks checkout's three ML-KEM offers, Kafka accepts none, X25519 lights red; *Replay handshake* to repeat |
| Exposure | click the customer-pii row in the timeline: the page jumps to the graph with its 10 hops traced and the Kafka hop thick |
| z sensitivity | click 2030 / 2033 / 2035 in the header (payment-card flips to at risk at 2030) |
| Best upgrade | *Replay the best fix* (or `#whatif=upg:kafka`, then the coupled pair): Kafka hops turn solid, the headline drops from 5 to 3.5 years, timeline rows show "was" |
| Waves | `explorer/index.html#tab=waves` |
