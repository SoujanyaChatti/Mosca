# Mosca: 2-minute demo video

**Runtime 1:58.0** (Devpost limit 2:00). 1920×1080, 30 fps, H.264 + AAC. Built by `make video`.

## Narration (as spoken, with timecodes)
Generated from `narration.json` and the measured voice-over (`timeline.js`). Captions for upload:
`video/out/mosca-demo.srt`.

| Time | Scene | Narration |
|---|---|---|
| 0:00–0:08 | harvest | Somebody is recording your encrypted traffic today. When a quantum computer arrives, they read it. Harvest now, decrypt later. |
| 0:08–0:25 | inequality | Michele Mosca wrote the risk as one inequality: if data must stay secret x years, migration takes y, and a quantum computer arrives in z, then x plus y greater than z means you're already late. Everyone guesses y. Mosca computes it from the graph. |
| 0:25–0:37 | graph | We loaded a real system, the OpenTelemetry Demo, into one Relate file: 18 services, 24 connections, every TLS library and the post-quantum groups it really offers. |
| 0:37–0:56 | handshake | Checkout runs Go, which offers hybrid ML-KEM by default. Kafka runs Java 25, which accepts none of it. The handshake still succeeds, on plain X25519, silently. 10 of 24 connections do this. 20 of 20 real OpenSSL handshakes confirm it. |
| 0:56–1:13 | exposure | Which data is exposed first? Customer email and address: 10 years secret, plus 2 years of migration, the longest upgrade chain, computed in Cypher, minus 7 years to 2033. Five years at risk. Session IDs: safe. |
| 1:13–1:29 | counterfactual | What should you fix first? Counting connections picks the Envoy config: it removes zero. Mosca applies each upgrade in a Relate transaction, recomputes, and rolls back. Kafka plus fraud detection removes 3.25 years. The store never changes. |
| 1:29–1:47 | agents | Agents ask the graph before touching crypto. Make checkout post-quantum only? HOLD: Kafka would break. Over 30 seeded runs, isolated agents file 2 false dones every run and break connections. With the graph and transactional claims: zero. Slower, and we report that too. |
| 1:47–1:57 | close | Two migration waves, done before NIST's 2030 deadline. One Relate file. No API keys. make demo. This is Mosca. |

## What is on screen
| Scene | Visual | Source of every figure |
|---|---|---|
| harvest | Ciphertext scrolling behind a REC light; "Harvest now. / Decrypt later." | NIST IR 8547 dates from the store's NIST node |
| inequality | `x + y > z`; timeline 2026–2040: y bar (2.0y, its task chain), x bar (10y), z at 2033, the +5.0y overrun hatched red | Q1 row for customer-pii |
| graph | The 18 services and 24 connections drawn layer by layer; 13 PQ solid, 11 classical dashed red; counters | `explorer_services` / `explorer_connections` |
| handshake | checkout (Go 1.27) offers three ML-KEM hybrids; kafka (JSSE 25) accepts none; X25519 negotiated; 10/24; 20/20 OpenSSL | Q2 fallback row, `results/handshakes.json` |
| exposure | Diverging bars for all five assets; x + y − z worked out; the task chain; `queries/critical_path.cypher` typed out verbatim | Q1 at z = 2033 |
| counterfactual | Degree pick (0.00y) vs one Relate transaction: BEGIN → apply → recompute → ROLLBACK; bars shrink and return; −3.25y | Q3 counterfactual + degree ranking |
| agents | Agent terminal: `preflight` → HOLD (pq_strict) and GO (enable_hybrid); experiment bars incl. the slower result | `tools.preflight`, `results/experiment.json` |
| close | Waves vs the NIST 2030 line; "One Relate file. No API keys. make demo"; red Mosca card | Q4 waves |

## Re-render or change it
```bash
make video                                  # data.js → voice (Kokoro) + timing → frames → video/out/mosca-demo.mp4
video/.tts/bin/python video/tts.py --sample # the same line in six voices → video/out/voices/ (set "voice" in narration.json)
cd video && node render.mjs stills 30 60    # PNG frames at those seconds, for checking
cd video && node render.mjs render --no-voice   # silent cut, to dub your own voice
```
Edit the words in `narration.json` (`text` = captions, `speak` = the same words spelled for the voice,
`cues` = the phrase each animation beat waits for), then `node render.mjs plan`: it re-times every
scene to the new voice-over and refuses a cut over 119.5 s. Open `scenes.html` in a browser to
preview (space, ←/→, 1–8). `tests/test_video.py` fails if a spoken number stops matching the graph.

**Recording your own voice instead** (recommended if you have 10 minutes): read each scene's line from the table above
into one file per scene, named `video/out/vo/<scene>.wav`, then run
`node render.mjs render` without `plan`. Scenes keep their timing, so keep each read within its slot.

## Disclosure for the submission
The animation code, narration and renderer were written by Claude Code under human direction; the
voice is synthetic (Kokoro-82M, open-weight, Apache-2.0, run locally, voice `af_heart`); no generative video, image or music model was used, and no
third-party footage, images or music appear. Every frame is drawn by the repo's own code from
`store/mosca.rl` and `results/`. Say this in the Devpost "AI tools" statement.
