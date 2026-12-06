"""Import any CycloneDX (>= 1.6) CBOM into aggregated CryptoAsset rows.

Raw component counts are large (a CA bundle alone has ~150 certificates), so assets are
aggregated per (service, kind, algorithm, directory[, expiry year]) with a count. Key
material (``value`` fields) is never copied into the graph.
"""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

from .services import ROOT

CBOM_DIR = ROOT / "data" / "raw" / "cbom"

_QV = re.compile(r"^(RSA|ECDSA|EC|ECDH|DH|DSA|Ed25519|Ed448|X25519|X448|secp|P-|brainpool)", re.I)
_PQ = re.compile(r"(ML-KEM|MLKEM|ML-DSA|MLDSA|SLH-DSA|SLHDSA|Kyber|Dilithium|SPHINCS|Falcon|FN-DSA)", re.I)


def quantum_vulnerable(name: str) -> bool | None:
    """True for Shor-breakable public-key algorithms, False for PQ / symmetric / hash, None if unknown."""
    if not name:
        return None
    if _PQ.search(name):
        return False
    if _QV.match(name) or re.search(r"-(RSA|ECDSA)$", name, re.I):
        return True
    if re.match(r"^(SHA|AES|HMAC|ChaCha|SHA3|BLAKE|MD5)", name, re.I):
        return False
    return None


def load(path: Path) -> dict:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as f:
        return json.load(f)


def parse(doc: dict, service: str | None, source: str, ref_year: int = 2026) -> list[dict]:
    if doc.get("bomFormat") != "CycloneDX":
        raise ValueError(f"{source}: not a CycloneDX document")
    major, minor = (int(x) for x in str(doc.get("specVersion", "0.0")).split(".")[:2])
    if (major, minor) < (1, 6):
        raise ValueError(f"{source}: CycloneDX {doc.get('specVersion')} < 1.6 has no cryptoProperties")
    comps = doc.get("components") or []
    by_ref = {c.get("bom-ref"): c for c in comps if c.get("bom-ref")}
    agg: dict = {}
    for c in comps:
        cp = c.get("cryptoProperties") or {}
        kind = cp.get("assetType")
        if not kind:
            continue
        locs = sorted({o.get("location", "") for o in (c.get("evidence") or {}).get("occurrences", [])}) or [""]
        loc = locs[0].rsplit("/", 1)[0] + "/" if "/" in locs[0].strip("/") else locs[0]  # aggregate by directory
        year = None
        if kind == "certificate":
            props = cp.get("certificateProperties") or {}
            sig = by_ref.get(props.get("signatureAlgorithmRef"), {})
            pub = by_ref.get(props.get("subjectPublicKeyRef"), {})
            alg = pub.get("name") or sig.get("name") or "unknown"
            role = "certificate"
            na = props.get("notValidAfter") or ""
            year = int(na[:4]) if na[:4].isdigit() else None
        elif kind == "algorithm":
            alg = c.get("name") or "unknown"
            role = (cp.get("algorithmProperties") or {}).get("primitive", "")
        elif kind == "related-crypto-material":
            alg = c.get("name") or "unknown"
            role = (cp.get("relatedCryptoMaterialProperties") or {}).get("type", "")
        else:
            alg, role = c.get("name") or "unknown", ""
        a = agg.setdefault((kind, alg, role, loc), {"count": 0, "years": []})
        a["count"] += 1
        if year:
            a["years"].append(year)
    out = []
    prefix = service or "repo"
    for (kind, alg, role, loc), a in sorted(agg.items()):
        ys = a["years"]
        out.append({
            "id": f"{prefix}:{kind}:{alg}:{role}:{loc}", "service": service, "kind": kind, "algorithm": alg,
            "role": role, "location": loc, "count": a["count"],
            "not_after_max": max(ys) if ys else None,
            "lifetime_years": (max(ys) - ref_year) if ys else None,
            "valid_after_2030": sum(1 for y in ys if y > 2030),
            "valid_after_2035": sum(1 for y in ys if y > 2035),
            "quantum_vulnerable": quantum_vulnerable(alg),
            "prov": "measured", "source": source,
        })
    return out


def load_all(ref_year: int = 2026, cbom_dir: Path = CBOM_DIR) -> list[dict]:
    """All CBOMs under data/raw/cbom. File name = service (or 'otel-demo-repo')."""
    rows: list[dict] = []
    for p in sorted(cbom_dir.glob("*.cdx.json*")):
        name = p.name.split(".cdx.json")[0]
        if p.stat().st_size == 0:
            continue
        service = None if name.endswith("-repo") else name
        rows += parse(load(p), service, f"data/raw/cbom/{p.name}", ref_year)
    return rows
