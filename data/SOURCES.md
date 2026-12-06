# Data sources

| What | Where | Version / commit | License |
|---|---|---|---|
| OpenTelemetry Demo (vendored subset: `.env`, `compose.yaml`, `compose.full.yaml`, Dockerfiles, `pb/demo.proto`, Envoy template, shipping `Cargo.toml`, accounting `Entities.cs`, Postgres `init.sql`) | https://github.com/open-telemetry/opentelemetry-demo → `data/raw/otel-demo/` | commit `2f1422df0fc348e9302fc3a196af4df9244e60e7` (2026-12-04) | Apache-2.0 (`data/raw/otel-demo/LICENSE`) |
| CBOMs (CycloneDX 1.7, gzipped) | produced by `cbomkit-theia` v1.1.x (https://github.com/cbomkit/cbomkit-theia, built from source at its default branch on 2026-12-05) over the OTel repo and each service's final base image → `data/raw/cbom/` | images as pinned in the vendored Dockerfiles / `.env` (tags; scanned 2026-12-05) | scanner Apache-2.0; output is metadata about public images |
| PQ capability matrix | `data/pqc_support.yaml` — every row cites an official URL (release notes, source at a tag, distro package index) | fetched 2026-12-05 | facts, cited |
| NIST IR 8547 (final) | https://csrc.nist.gov/pubs/ir/8547/final, PDF https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf | October 2026 | US Government work |
| Scenario assumptions | `data/assumptions.yaml`, `data/scenario/native-tls.yaml` | — | this repo (Apache-2.0) |

## Images scanned for CBOMs

The file name is the service; the image is that service's final stage (or its `image:`).
`checkout` and `product-catalog` share `gcr.io/distroless/static-debian12`; `ad` and
`recommendation` share `eclipse-temurin:24.0.2_12-jre`.

## Reproduce

```
make rebuild          # raw data -> store/mosca.rl (deterministic)
```
To re-vendor: check out the commit above and copy the listed files. To re-scan: build
cbomkit-theia and run `cbomkit-theia image <image>` per row (set `DOCKER_CONFIG` to an empty
directory to pull anonymously).
