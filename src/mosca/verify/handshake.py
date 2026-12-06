"""S-3 reality anchor: real OpenSSL >= 3.5 handshakes for a sample of modelled pairs.

For each sampled connection, run ``openssl s_server`` with the server side's active group
list and ``openssl s_client`` with the client side's list, and record the group OpenSSL
actually negotiates (or the failure). This checks the negotiation *model* against a real
TLS 1.3 implementation; it does not run each service's own stack (JSSE, Go, BoringSSL).

A throwaway key/cert is generated in a temp dir per run and deleted; nothing is committed.
Results: results/handshakes.json (ingested as Evidence nodes by `mosca rebuild`).
"""
from __future__ import annotations

import json
import re
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from mosca.graph import ops
from mosca.graph.broker import Broker
from mosca.model.negotiate import Stack, is_pq, negotiate

_TEMP_KEY = {"X25519": "X25519", "X448": "X448", "prime256v1": "secp256r1", "secp384r1": "secp384r1",
             "secp521r1": "secp521r1"}


def openssl_version() -> tuple[str, tuple[int, int]]:
    exe = shutil.which("openssl")
    if not exe:
        return "", (0, 0)
    out = subprocess.run([exe, "version"], capture_output=True, text=True).stdout.strip()
    m = re.search(r"OpenSSL (\d+)\.(\d+)", out)
    return out, ((int(m.group(1)), int(m.group(2))) if m else (0, 0))


def _port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def handshake(client_groups: list[str], server_groups: list[str], workdir: Path) -> dict:
    port = _port()
    srv = subprocess.Popen(["openssl", "s_server", "-accept", str(port), "-cert", str(workdir / "c.pem"),
                            "-key", str(workdir / "k.pem"), "-tls1_3", "-groups", ":".join(server_groups),
                            "-naccept", "1"], stdin=subprocess.PIPE,  # open stdin: s_server exits on stdin EOF
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        deadline = time.time() + 10
        while time.time() < deadline:  # s_server prints ACCEPT once listening (a probe would use up -naccept)
            line = srv.stdout.readline()
            if not line or "ACCEPT" in line:
                break
        cli = subprocess.run(["openssl", "s_client", "-connect", f"127.0.0.1:{port}", "-tls1_3",
                              "-groups", ":".join(client_groups)], input="", capture_output=True, text=True, timeout=20)
        text = cli.stdout + cli.stderr
    finally:
        srv.kill()
        srv.wait()
    m = re.search(r"Negotiated TLS1\.3 group: (\S+)", text)
    group = m.group(1) if m else None
    if not group:
        m = re.search(r"(?:Peer|Server) Temp Key: ([^,\s]+)", text)
        if m:
            group = _TEMP_KEY.get(m.group(1), m.group(1))
        elif m2 := re.search(r"ECDH, (\S+),", text):
            group = _TEMP_KEY.get(m2.group(1), m2.group(1))
    failed = group is None or "handshake failure" in text or "alert number 40" in text
    state = "broken" if failed else ("pq" if is_pq(group) else "classical")
    line = next((ln.strip() for ln in text.splitlines() if "group" in ln.lower() or "Temp Key" in ln
                 or "alert" in ln), "")
    return {"negotiated": None if failed else group, "state": state, "openssl_line": line}


def sample(b: Broker) -> list[dict]:
    """Every non-PQ connection, a few PQ ones, and the pq_strict counterpart of each fallback hop."""
    rows = b.read(lambda tx: ops.compute_negotiations(tx))
    out = []
    pq = [r for r in rows if r["state"] == "pq"][:3]
    for r in [x for x in rows if x["state"] != "pq"] + pq:
        out.append({"connection": r["id"], "case": "as modelled", "client_groups": r["client_groups"],
                    "server_groups": r["server_groups"], "model_state": r["state"], "model_group": r["group"]})
        if r["fallback"] and r["client_pq"]:  # what if the client went PQ-only?
            strict = [g for g in r["client_groups"] if is_pq(g)]
            o = negotiate(Stack(tuple(strict), tuple(strict)), Stack(tuple(r["server_groups"]), tuple(r["server_groups"])))
            out.append({"connection": r["id"], "case": "client pq_strict", "client_groups": strict,
                        "server_groups": r["server_groups"], "model_state": o.state, "model_group": o.group})
    return out


def run(store: Path, out: Path) -> dict:
    ver, (major, minor) = openssl_version()
    if (major, minor) < (3, 5):
        msg = f"skipped: needs OpenSSL >= 3.5 on PATH (found {ver or 'none'})"
        print(msg)
        return {"skipped": msg}
    with Broker.open(store, read_only=True) as b:
        cases = sample(b)
    tmp = Path(tempfile.mkdtemp(prefix="mosca-hs-"))
    try:
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes",
                        "-keyout", str(tmp / "k.pem"), "-out", str(tmp / "c.pem"), "-days", "1", "-subj", "/CN=localhost"],
                       check=True, capture_output=True)
        results = []
        for c in cases:
            h = handshake(c["client_groups"], c["server_groups"], tmp)
            agree = h["state"] == c["model_state"] and (h["negotiated"] == c["model_group"])
            results.append({**c, "real_state": h["state"], "real_group": h["negotiated"],
                            "agrees_with_model": agree, "openssl_line": h["openssl_line"]})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    report = {"openssl": ver, "note": "OpenSSL emulates each side's measured group list; it is not each service's own stack.",
              "agreement": f"{sum(r['agrees_with_model'] for r in results)}/{len(results)}", "results": results}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
    for r in results:
        print(f"{r['connection']:<34} {r['case']:<16} model={r['model_state']}:{r['model_group']}  "
              f"real={r['real_state']}:{r['real_group']} [measured: {ver}]  {'agree' if r['agrees_with_model'] else 'DISAGREE'}")
    print(f"agreement {report['agreement']} → {out}")
    return report
