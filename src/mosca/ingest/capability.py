"""Resolve each service's runtime TLS library from its final image + data/pqc_support.yaml.

Output per service: the Runtime it runs, the TlsLib that runtime uses, an optional
application-level group override, and the upgrade path to PQ (if any). Every value
carries provenance: measured (Dockerfile / cited row), computed (derived), assumed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import dockerfile as df
from .services import ROOT, ServiceRec

PQC_PATH = ROOT / "data" / "pqc_support.yaml"


def load_matrix(path: Path = PQC_PATH) -> dict:
    return yaml.safe_load(path.read_text())


@dataclass
class RuntimeRec:
    id: str
    name: str
    version: str
    os_release: str | None
    lib: str
    prov: str
    source: str


@dataclass
class UpgradeStep:
    id: str
    kind: str
    description: str
    requires: list[str] = field(default_factory=list)
    upgrade_to: str | None = None      # Runtime id the service moves to
    sets_policy: str | None = None     # e.g. hybrid
    shared: bool = False               # e.g. a vendor_wait shared across services
    prov: str = "computed"
    source: str = ""


@dataclass
class ServiceStack:
    name: str
    language: str
    image: str
    image_source: str
    runtime: RuntimeRec
    override: list[str] | None = None
    override_source: str | None = None
    target_runtimes: list[RuntimeRec] = field(default_factory=list)
    plan: list[UpgradeStep] = field(default_factory=list)   # terminal step last
    notes: list[str] = field(default_factory=list)


def _os_from_tag(tag: str, name: str) -> str | None:
    m = re.search(r"alpine(3\.\d+)", tag)
    if m:
        return f"alpine-{m.group(1)}"
    if name == "alpine":
        return "alpine-" + ".".join(tag.split(".")[:2])
    for codename, rel in (("bookworm", "debian-12"), ("trixie", "debian-13")):
        if codename in tag:
            return rel
    m = re.search(r"debian(1[23])", name + tag)
    return f"debian-{m.group(1)}" if m else None


def resolve(svc: ServiceRec, M: dict) -> ServiceStack:
    """Map one service to its TLS stack. Rules are ordered and explicit (no guessing)."""
    if svc.dockerfile:
        st = df.parse(svc.dockerfile)
        img, line = st.final, st.final_line
        builder = st.builder
        src = f"{st.source}:{line}"
    else:
        img = df.image_ref(svc.image)
        builder = None
        src = svc.source
    name, tag = img.name, img.tag
    osm = M["os_openssl"]
    rt = M["runtimes"]

    def os_rt(lang: str, ver: str, os_rel: str, extra_src: str = "") -> RuntimeRec:
        row = osm[os_rel]
        return RuntimeRec(f"{lang}-{ver}@{os_rel}", lang, ver, os_rel, row["lib"], "measured",
                          f"{src}; {row['source']}" + (f"; {extra_src}" if extra_src else ""))

    s: ServiceStack
    if name == "envoy":
        ver = tag.lstrip("v")
        r = RuntimeRec(f"envoy-{ver}", "envoy", ver, None, "boringssl-envoy-1.40", "measured", src)
        ov = M["app_overrides"]["envoy"]
        s = ServiceStack(svc.name, "C++ (Envoy)", img.raw, src, r, ov["groups"], ov["source"])
    elif name == "eclipse-temurin" or name.startswith("java"):
        major = re.match(r"(\d+)", tag).group(1) if name == "eclipse-temurin" else re.match(r"java(\d+)", name).group(1)
        r = RuntimeRec(f"java-{major}", "java", major, _os_from_tag(tag, name), f"jsse-{major}", "measured", src)
        s = ServiceStack(svc.name, "Java/Kotlin", img.raw, src, r)
    elif name == "kafka":
        row = rt["apache-kafka-4.4.0"]
        r = RuntimeRec(f"java-{row['java']}@kafka-{tag}", "java", row["java"], "alpine", row["lib"], "measured",
                       f"{src}; {row['source']}")
        s = ServiceStack(svc.name, "Java (Kafka)", img.raw, src, r)
    elif name in ("aspnet", "runtime-deps"):
        ver = tag.split("-")[0]
        os_rel = _os_from_tag(tag, name) or rt[f"dotnet-aspnet-{ver}"]["os_release"]
        extra = "" if "alpine" in tag else rt[f"dotnet-aspnet-{ver}"]["source"]
        s = ServiceStack(svc.name, ".NET", img.raw, src, os_rt("dotnet", ver.split(".")[0], os_rel, extra))
    elif name.startswith("static-debian") and builder and builder.name == "golang":
        ver = builder.tag.split("-")[0]
        minor = ".".join(ver.split(".")[:2])
        r = RuntimeRec(f"go-{ver}", "go", ver, None, f"go-crypto-tls-{minor}", "measured",
                       f"{src}; builder {builder.raw.split('@')[0]}")
        s = ServiceStack(svc.name, "Go", img.raw, src, r)
    elif name.startswith("nodejs"):
        major = re.match(r"nodejs(\d+)", name).group(1)
        row = rt[f"node-{major}"]
        r = RuntimeRec(f"node-{major}", "node", major, _os_from_tag(tag, name), row["lib"],
                       "measured" if major != "24" else "computed", f"{src}; {row['source']}")
        s = ServiceStack(svc.name, "TypeScript/Node", img.raw, src, r)
        if row.get("notes"):
            s.notes.append(row["notes"])
    elif name == "alpine":
        s = ServiceStack(svc.name, "C++ (gRPC)", img.raw, src,
                         os_rt("cpp-grpc", "alpine", _os_from_tag(tag, name), rt["alpine-grpc-cpp"]["source"]))
    elif name in ("ruby", "php", "python"):
        lang = {"ruby": "Ruby", "php": "PHP", "python": "Python"}[name]
        s = ServiceStack(svc.name, lang, img.raw, src, os_rt(name, tag.split("-")[0], _os_from_tag(tag, name)))
    elif name.startswith("cc-debian") and builder and builder.name == "rust":
        r = RuntimeRec("rust-rustls-0.23", "rust", builder.tag.split("-")[0], _os_from_tag(tag, name),
                       "rustls-0.23-aws-lc-rs", "assumed", f"{src}; data/raw/otel-demo/src/shipping/Cargo.toml (awc without TLS features)")
        s = ServiceStack(svc.name, "Rust", img.raw, src, r,
                         notes=["no TLS compiled in; scenario assumes rustls + aws-lc-rs"])
    elif name == "postgres":
        row = rt[f"postgres-{tag}"]
        ov = M["app_overrides"]["postgres"]
        s = ServiceStack(svc.name, "PostgreSQL", img.raw, src,
                         os_rt("postgres", tag, row["os_release"], row["source"]), ov["groups"], ov["source"])
    elif name == "valkey":
        s = ServiceStack(svc.name, "Valkey", img.raw, src, os_rt("valkey", tag.split("-")[0], _os_from_tag(tag, name)))
    else:
        raise ValueError(f"no capability rule for image {img.raw} ({svc.name})")

    _plan(s, builder, M)
    return s


def lib_row(M: dict, lib_id: str) -> dict:
    return next(r for r in M["libraries"] if r["id"] == lib_id)


def lib_pq(M: dict, lib_id: str) -> tuple[bool, bool]:
    """(supports PQ, PQ in default list) for a library id."""
    from mosca.model.negotiate import is_pq
    row = lib_row(M, lib_id)
    return any(is_pq(g) for g in row["supported"]), any(is_pq(g) for g in row["default"])


def _plan(s: ServiceStack, builder, M: dict) -> None:
    """Derive the upgrade chain that makes this endpoint offer/accept a PQ group."""
    supports, default = lib_pq(M, s.runtime.lib)
    active_has_pq = default and not s.override
    if active_has_pq:
        return
    n = s.name
    if supports:  # capable, but the active list (override) omits PQ -> config change
        setting = "ecdh_curves" if s.runtime.name == "envoy" else "ssl_groups"
        s.plan.append(UpgradeStep(f"cfg:{n}", "config_change",
                                  f"{n}: add X25519MLKEM768 to {setting}", sets_policy="hybrid",
                                  source=s.override_source or ""))
        return
    r = s.runtime
    if r.lib == "openssl-3.0":  # Debian 12 base image -> Debian 13 (OpenSSL 3.5)
        tgt = RuntimeRec(r.id.replace("debian-12", "debian-13"), r.name, r.version, "debian-13", "openssl-3.5",
                         "computed", M["os_openssl"]["debian-13"]["source"])
        s.target_runtimes.append(tgt)
        s.plan.append(UpgradeStep(f"upg:{n}", "base_image_upgrade",
                                  f"{n}: base image bookworm -> trixie (OpenSSL 3.0 -> 3.5)", upgrade_to=tgt.id,
                                  source=M["os_openssl"]["debian-13"]["source"]))
        return
    if r.lib.startswith("jsse-"):
        tgt = RuntimeRec("java-27" + (r.id.split("@", 1)[1].join(["@", ""]) if "@" in r.id else ""), "java", "27",
                         r.os_release, "jsse-27", "computed", lib_row(M, "jsse-27")["source"])
        s.target_runtimes.append(tgt)
        if s.language.startswith("Java (Kafka)"):
            s.plan.append(UpgradeStep("vendor:kafka-image-jdk27", "vendor_wait",
                                      "Apache Kafka publishes / certifies an image on JRE 27+ (official image ships Temurin 25)",
                                      shared=True, prov="assumed", source=M["runtimes"]["apache-kafka-4.4.0"]["source"]))
            s.plan.append(UpgradeStep(f"upg:{n}", "image_rebuild", f"{n}: rebuild broker image on JRE 27 (JEP 527 hybrid TLS)",
                                      requires=["vendor:kafka-image-jdk27"], upgrade_to=tgt.id,
                                      source=lib_row(M, "jsse-27")["source"]))
            return
        req = []
        if builder is not None and re.search(r"jdk", builder.tag) and builder.name in ("gradle", "eclipse-temurin"):
            s.plan.append(UpgradeStep(f"tool:{n}", "build_toolchain_upgrade",
                                      f"{n}: builder {builder.name}:{builder.tag} -> JDK 27 toolchain",
                                      source=f"data/raw/otel-demo/{s.image_source.split(':')[0].split('data/raw/otel-demo/')[-1]}"))
            req = [f"tool:{n}"]
        s.plan.append(UpgradeStep(f"upg:{n}", "runtime_major_upgrade", f"{n}: JDK {r.version} -> 27 (JEP 527 hybrid TLS)",
                                  requires=req, upgrade_to=tgt.id, source=lib_row(M, "jsse-27")["source"]))
        return
    raise ValueError(f"{n}: no upgrade rule for {r.lib}")
