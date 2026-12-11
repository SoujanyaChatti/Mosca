# Mosca: 2-minute demo video

**Runtime 1:52.3** (Devpost limit 2:00). 1920×1080, 30 fps, H.264 + AAC. Built by `make video`.

**75 seconds of it is a real screen recording of the explorer** (`explorer/index.html`, generated
from `store/mosca.rl`), driven by a scripted cursor in Chrome and timed to the narration. The
opening hook, the agents/experiment section and the closing card are animated (`scenes.html`)
because the explorer doesn't show them.

## Narration (as spoken, with timecodes)
Generated from `narration.json` and the measured voice-over (`timeline.js`). Captions for upload:
`video/out/mosca-demo.srt`.

| Time | Scene | Narration |
|---|---|---|
| 0:00–0:08 | harvest (animation) | Somebody is recording your encrypted traffic today. When a quantum computer arrives, they read it. Harvest now, decrypt later. |
| 0:08–0:24 | site_hero (screen recording) | This is Mosca's explorer, built from one Relate file that holds a real system: 18 services and 24 connections. The headline is computed from the graph. Change the year a quantum computer arrives, and every number recomputes. |
| 0:24–0:37 | site_timeline (screen recording) | Each row is Mosca's inequality: x, years the data must stay secret, plus y, years to migrate, computed in Cypher from the chain of upgrades, minus z. Red means readable while still secret. |
| 0:37–0:49 | site_graph (screen recording) | Click customer PII, and the graph traces every hop it crosses. Each connection is its own node in Relate, linked to both sides' TLS stacks and the data it carries. |
| 0:49–1:06 | site_handshake (screen recording) | Its weakest hop runs to Kafka. Checkout offers hybrid ML-KEM; Kafka, on Java 25, accepts none. They settle on X25519, silently. 10 of 24 connections do this, and 20 of 20 real OpenSSL handshakes agree. |
| 1:06–1:23 | site_fix (screen recording) | What to fix first? Counting connections picks a config that removes zero. Mosca applies each upgrade in a Relate transaction, recomputes, and rolls back. Kafka with fraud detection removes 3.25 years, and the store never changes. |
| 1:23–1:41 | agents (animation) | Agents ask the graph before touching crypto. Make checkout post-quantum only? HOLD: Kafka would break. Over 30 seeded runs, isolated agents file 2 false dones every run and break connections. With the graph and transactional claims: zero. Slower, and we report that too. |
| 1:41–1:52 | close (animation) | Two migration waves, done before NIST's 2030 deadline. One Relate file. No API keys. make demo. This is Mosca. |

## What happens on screen
| Scene | On screen |
|---|---|
| harvest | Ciphertext scrolling behind a REC light; "Harvest now. / Decrypt later."; NIST IR 8547 dates. Red wipe into the recording. |
| site_hero | The explorer's computed headline (5 years). The cursor clicks z = 2030 → 2035 → 2033 and the headline and figures recompute each time. |
| site_timeline | Scrolls to "Mosca's inequality, per data asset"; the cursor points at x, then the hatched y, then the z line, then the red overrun on customer-pii. |
| site_graph | Clicks the customer-pii row; the page scrolls itself to the graph and lights every hop it crosses; the detail panel lists them. |
| site_handshake | Scrolls to the silent-fallback section, clicks "Replay handshake" (checkout→kafka settles on X25519), then picks another fallback from the 10. |
| site_fix | Opens "Fix first": the degree pick removes 0; clicks #1 (fraud-detection + kafka, −3.25 y), then scrolls to the top where the headline now reads 3.5 years with "Back to today". |
| agents | Agent terminal: `preflight` → HOLD (pq_strict) and GO (enable_hybrid); experiment bars incl. the slower result. |
| close | Waves vs the NIST 2030 line; "One Relate file. No API keys. make demo"; red Mosca card. |

## Re-render or change it
```bash
make video                                  # data.js → voice (Kokoro) + timing → animation + recording → video/out/mosca-demo.mp4
cd video && node render.mjs web             # just the explorer recording → out/web.mp4 + out/web-stills/ (for checking)
cd video && node render.mjs stills 4 90     # animation frames at those seconds
cd video && node render.mjs render --no-voice   # silent cut, to dub your own voice
```
Words: `narration.json` (`text` = captions, `speak` = spelled for the voice, `cues` = phrases the
actions wait for); then `node render.mjs plan` re-times every scene and refuses a cut over 119.5 s.
Clicks and scrolls: `demo.mjs` (`script()`). Animation: `scenes.html` (open it in a browser to preview).
`tests/test_video.py` fails if a spoken number stops matching the graph.

**Recording your own voice instead:** read each scene's line into `video/out/vo/<scene>.wav` and run
`node render.mjs render` without `plan`. Keep each read within its slot.

## Disclosure for the submission
The animation code, the recording script, the narration and the renderer were written by Claude Code under
human direction; the voice is synthetic (Kokoro-82M, open-weight, Apache-2.0, run locally, voice
`af_heart`). No generative video, image or music model was used and no third-party footage, images or
music appear: the recorded page is the project's own explorer and the animation is drawn by the repo's
code from `store/mosca.rl` and `results/`.
