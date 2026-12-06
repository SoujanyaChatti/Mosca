"""Services and client->server connections from the vendored OpenTelemetry Demo.

Measured inputs: compose files + .env address variables + the Envoy config.
Every edge cites the env var (or Envoy cluster) and the file:line it came from.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw" / "otel-demo"
COMPOSE_FILES = ("compose.yaml", "compose.full.yaml")

# Telemetry / control plane: no business data flows over them (see docs/DECISIONS.md).
EXCLUDED = {
    "otel-collector", "jaeger", "grafana", "prometheus", "opensearch", "flagd", "flagd-ui",
    "image-provider", "telemetry-docs", "agent", "chatbot", "mcp", "opamp-server", "firepit",
    "llm", "frontend-proxy-tests", "react-native-app",
}

# Env var name -> protocol. Anything else that resolves to a service is gRPC.
_PROTOCOL_HINTS = [
    (re.compile(r"^KAFKA_ADDR$"), "kafka"),
    (re.compile(r"^VALKEY_ADDR$"), "redis"),
    (re.compile(r"^DB_CONNECTION_STRING$"), "postgres"),
    (re.compile(r"^LOCUST_HOST$"), "http"),
]
_ADDR_VARS = re.compile(r"^([A-Z_]+_ADDR|LOCUST_HOST|DB_CONNECTION_STRING)$")


@dataclass
class ServiceRec:
    name: str
    dockerfile: str | None          # repo-relative path inside data/raw/otel-demo
    image: str | None               # for services without a Dockerfile
    source: str


@dataclass
class EdgeRec:
    client: str
    server: str
    protocol: str
    port: int | None
    tls_as_shipped: bool
    source: str
    via: str                        # env var or envoy cluster
    notes: list[str] = field(default_factory=list)


def load_env(path: Path = RAW / ".env") -> dict[str, str]:
    """Parse .env and resolve ${VAR} references (deterministically, in file order)."""
    env: dict[str, str] = {}
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip() if not line.lstrip().startswith("#") else ""
        if not line or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
    for _ in range(5):
        for k, v in env.items():
            env[k] = re.sub(r"\$\{([A-Z0-9_]+)\}", lambda m: env.get(m.group(1), m.group(0)), v)
    return env


def _line_of(path: Path, needle: str, after: str | None = None) -> int:
    lines = path.read_text().splitlines()
    start = 0
    if after is not None:
        for i, ln in enumerate(lines):
            if re.match(rf"^\s{{2}}{re.escape(after)}:\s*$", ln):
                start = i
                break
    for i in range(start, len(lines)):
        if needle in lines[i]:
            return i + 1
    return 0


def _resolve(value: str, env: dict[str, str]) -> str:
    return re.sub(r"\$\{([A-Z0-9_]+)\}", lambda m: env.get(m.group(1), ""), value)


def _host_port(value: str) -> tuple[str, int | None]:
    v = re.sub(r"^[a-z]+://", "", value)
    if "Host=" in v:  # .NET connection string
        host = re.search(r"Host=([^;]+)", v).group(1)
        return host, 5432
    if "@" in v:  # postgres://user:pw@host/db
        v = v.split("@", 1)[1]
    hostport = v.split("/", 1)[0].split("?", 1)[0]
    if ":" in hostport:
        h, p = hostport.split(":", 1)
        return h, int(p) if p.isdigit() else None
    return hostport, (5432 if "postgres" in value else None)


def load_compose() -> dict[str, dict]:
    """Merged service definitions across the compose files, with their source file."""
    merged: dict[str, dict] = {}
    for fname in COMPOSE_FILES:
        doc = yaml.safe_load((RAW / fname).read_text())
        for name, svc in sorted((doc.get("services") or {}).items()):
            cur = merged.setdefault(name, {"_files": [], "environment": []})
            cur["_files"].append(fname)
            env = svc.get("environment") or []
            if isinstance(env, dict):
                env = [f"{k}={v}" for k, v in env.items()]
            cur["environment"] += [(fname, e) for e in env]
            for k in ("image", "build"):
                if svc.get(k) and k not in cur:
                    cur[k] = (fname, svc[k])
    return merged


def services(env: dict[str, str] | None = None) -> list[ServiceRec]:
    env = env or load_env()
    out = []
    for name, svc in sorted(load_compose().items()):
        if name in EXCLUDED:
            continue
        df = None
        image = None
        if "build" in svc:
            fname, b = svc["build"]
            df = _resolve(b.get("dockerfile", ""), env).lstrip("./") if isinstance(b, dict) else None
            df = df if df and df.startswith("src/") else (df and "src/" + df.split("src/", 1)[-1])
            src = f"data/raw/otel-demo/{fname}:{_line_of(RAW / fname, 'dockerfile:', after=name)}"
        elif "image" in svc:
            fname, img = svc["image"]
            image = _resolve(img, env)
            src = f"data/raw/otel-demo/{fname}:{_line_of(RAW / fname, 'image:', after=name)}"
        else:
            continue
        out.append(ServiceRec(name, df, image, src))
    return out


def edges(env: dict[str, str] | None = None) -> list[EdgeRec]:
    env = env or load_env()
    compose = load_compose()
    names = {s.name for s in services(env)}
    host_to_service = {n: n for n in names}
    found: dict[tuple[str, str, str], EdgeRec] = {}

    for name, svc in sorted(compose.items()):
        if name not in names:
            continue
        for fname, entry in svc["environment"]:
            var = entry.split("=", 1)[0]
            if not _ADDR_VARS.match(var) or var in ("FRONTEND_ADDR", "ENVOY_ADDR"):
                continue  # own listen address, not an outbound edge
            raw = entry.split("=", 1)[1] if "=" in entry else env.get(var, "")
            value = _resolve(raw, env)
            host, port = _host_port(value)
            server = host_to_service.get(host)
            if not server or server == name:
                continue
            protocol = next((p for rx, p in _PROTOCOL_HINTS if rx.match(var)), None)
            if protocol is None:
                protocol = "http" if value.startswith("http://") else "grpc"
            tls = _tls_as_shipped(protocol, value, env)
            rec = EdgeRec(name, server, protocol, port, tls,
                          f"data/raw/otel-demo/{fname}:{_line_of(RAW / fname, var, after=name)}", var)
            found.setdefault((name, server, protocol), rec)

    # Envoy (frontend-proxy) upstream clusters: a TLS-terminating split point.
    envoy = RAW / "src/frontend-proxy/envoy.tmpl.yaml"
    text = envoy.read_text()
    for m in re.finditer(r"cluster_name: ([\w-]+)\n(?:.*\n){0,6}?\s+address: \$\{(\w+)_HOST\}", text):
        host = env.get(f"{m.group(2)}_HOST", "")
        server = host_to_service.get(host)
        if "frontend-proxy" in names and server and server != "frontend-proxy":
            line = text[: m.start()].count("\n") + 1
            found.setdefault(("frontend-proxy", server, "http"), EdgeRec(
                "frontend-proxy", server, "http", None, "transport_socket" in text,
                f"data/raw/otel-demo/src/frontend-proxy/envoy.tmpl.yaml:{line}", f"envoy cluster {m.group(1)}",
                ["Envoy terminates the client connection and opens a new one (two hops)"]))
    return [found[k] for k in sorted(found)]


def _tls_as_shipped(protocol: str, value: str, env: dict[str, str]) -> bool:
    if value.startswith("https://"):
        return True
    if protocol == "postgres":
        # libpq: TLS only when sslmode=require/verify-*; Npgsql: only with "SSL Mode=Require"
        return bool(re.search(r"sslmode=(require|verify)|SSL Mode=(Require|Verify)", value, re.I))
    if protocol == "kafka":
        return env.get("KAFKA_SECURITY_PROTOCOL", "PLAINTEXT").upper() in ("SSL", "SASL_SSL")
    return False  # gRPC/HTTP addresses in the demo are plaintext (no TLS credentials configured)
