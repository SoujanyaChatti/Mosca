"""Data assets, retention x, flows, efforts and z presets from data/assumptions.yaml (prov: assumed)."""
from __future__ import annotations

from pathlib import Path

import yaml

from .services import ROOT

ASSUMPTIONS = ROOT / "data" / "assumptions.yaml"
SCENARIO = ROOT / "data" / "scenario" / "native-tls.yaml"


def load(path: Path = ASSUMPTIONS) -> dict:
    return yaml.safe_load(path.read_text())


def scenario(path: Path = SCENARIO) -> dict:
    return yaml.safe_load(path.read_text())


def z_of(z_year: int, A: dict | None = None) -> float:
    A = A or load()
    return float(z_year - A["base_year"])
