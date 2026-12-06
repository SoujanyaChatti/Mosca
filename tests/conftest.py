import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from mosca.graph.broker import Broker  # noqa: E402

STORE = ROOT / "store" / "mosca.rl"


@pytest.fixture
def store_copy(tmp_path) -> Path:
    """A private copy of the committed store; tests never touch store/mosca.rl."""
    p = tmp_path / "mosca.rl"
    shutil.copyfile(STORE, p)
    return p


@pytest.fixture
def broker(store_copy):
    b = Broker.open(store_copy)
    yield b
    b.close()
