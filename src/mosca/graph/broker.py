"""Single-writer graph broker: the ONLY place in Mosca that calls ``relate.connect()``.

Relate allows one writer connection per store (a second open, even read-only,
raises ``storage locked``) and connections are thread-affine. So the broker owns
exactly one connection per store path, on one dedicated thread, and every caller
(CLI, MCP tools, simulator, analysis) submits work to that thread through a queue.

Every write is one explicit transaction: ``autocommit=False`` -> statements ->
``commit()``; any exception (including a ``Refusal``) -> ``rollback()``.
"""
from __future__ import annotations

import queue
import re
import threading
from concurrent.futures import Future
from pathlib import Path
from typing import Any, Callable

import relate

QUERIES_DIR = Path(__file__).resolve().parents[3] / "queries"
_WRITE_KEYWORDS = re.compile(r"\b(CREATE|MERGE|SET|DELETE|REMOVE|DROP|DETACH|LOAD|FOREACH|CALL)\b", re.I)


class Refusal(Exception):
    """A failed precondition. The transaction is rolled back and the reason returned."""

    def __init__(self, reason: str, **details: Any):
        super().__init__(reason)
        self.reason = reason
        self.details = details

    def as_dict(self) -> dict:
        return {"ok": False, "refused": True, "reason": self.reason, **self.details}


def load_query(name: str) -> str:
    """Load a product query from queries/<name>.cypher (header comments stripped)."""
    text = (QUERIES_DIR / f"{name}.cypher").read_text()
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("//")]
    return "\n".join(lines).strip().rstrip(";")


def load_statements(name: str) -> list[str]:
    """Load a multi-statement file (statements separated by ';')."""
    text = "\n".join(ln for ln in (QUERIES_DIR / f"{name}.cypher").read_text().splitlines()
                     if not ln.lstrip().startswith("//"))
    return [s.strip() for s in text.split(";") if s.strip()]


class Tx:
    """Handle passed to work functions running on the broker thread."""

    def __init__(self, conn):
        self._conn = conn

    def run(self, cypher: str, params: dict | None = None) -> list[dict]:
        cur = self._conn.execute(cypher, params or {})
        try:
            return cur.fetchall()
        except Exception:  # statements without a result set
            return []

    def q(self, name: str, params: dict | None = None) -> list[dict]:
        """Run a named query from queries/."""
        return self.run(load_query(name), params)

    def qs(self, name: str, params: dict | None = None) -> None:
        """Run every statement of a multi-statement file from queries/ (same transaction)."""
        for stmt in load_statements(name):
            self.run(stmt, params)


class Broker:
    """Owns one Relate connection on one thread. Use ``Broker.open(path)``."""

    _registry: dict[str, "Broker"] = {}
    _registry_lock = threading.Lock()

    def __init__(self, path: str, read_only: bool = False):
        self.path = path
        self.read_only = read_only
        self._q: queue.Queue = queue.Queue()
        self._ready: Future = Future()
        self._thread = threading.Thread(target=self._loop, name=f"relate-broker:{path}", daemon=True)
        self._thread.start()
        self._ready.result()  # re-raise open errors (e.g. storage locked) in the caller

    # --- lifecycle -------------------------------------------------------
    @classmethod
    def open(cls, path: str | Path, read_only: bool = False) -> "Broker":
        key = str(Path(path).resolve()) if str(path) != ":memory:" else f":memory:{id(object())}"
        with cls._registry_lock:
            b = cls._registry.get(key)
            if b is None or b._closed:
                b = cls(str(path), read_only=read_only)
                b._key = key
                cls._registry[key] = b
            return b

    _closed = False
    _key = ""

    def close(self) -> None:
        if self._closed:
            return
        fut: Future = Future()
        self._q.put(("__close__", fut))
        fut.result()
        self._thread.join(timeout=5)
        self._closed = True
        with self._registry_lock:
            if self._registry.get(self._key) is self:
                del self._registry[self._key]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _loop(self) -> None:
        try:
            conn = relate.connect(self.path, read_only=self.read_only) if self.read_only else relate.connect(self.path)
        except Exception as e:  # noqa: BLE001
            self._ready.set_exception(e)
            return
        self._ready.set_result(True)
        while True:
            item = self._q.get()
            if item[0] == "__close__":
                try:
                    conn.close()
                finally:
                    item[1].set_result(True)
                return
            fn, fut = item
            if fut.set_running_or_notify_cancel():
                try:
                    fut.set_result(fn(conn))
                except BaseException as e:  # noqa: BLE001
                    fut.set_exception(e)

    def _submit(self, fn: Callable[[Any], Any]) -> Any:
        if self._closed:
            raise RuntimeError("broker is closed")
        if threading.current_thread() is self._thread:
            raise RuntimeError("re-entrant broker call from the broker thread")
        fut: Future = Future()
        self._q.put((fn, fut))
        return fut.result()

    # --- public API ------------------------------------------------------
    def read(self, fn: Callable[[Tx], Any]) -> Any:
        """Run ``fn(tx)`` in a transaction that is ALWAYS rolled back."""

        def work(conn):
            conn.autocommit = False
            try:
                return fn(Tx(conn))
            finally:
                conn.rollback()
                conn.autocommit = True

        return self._submit(work)

    def write(self, fn: Callable[[Tx], Any]) -> Any:
        """Run ``fn(tx)`` as ONE explicit transaction. ``Refusal`` -> rollback + structured dict."""
        if self.read_only:
            raise RuntimeError("broker opened read-only")

        def work(conn):
            conn.autocommit = False
            try:
                result = fn(Tx(conn))
                conn.commit()
                return result
            except Refusal as r:
                conn.rollback()
                return r.as_dict()
            except BaseException:
                conn.rollback()
                raise
            finally:
                conn.autocommit = True

        return self._submit(work)

    def whatif(self, fn: Callable[[Tx], Any]) -> Any:
        """Apply hypothetical writes and read the outcome; ALWAYS rolled back."""
        return self.read(fn)

    def query(self, name: str, params: dict | None = None) -> list[dict]:
        return self.read(lambda tx: tx.q(name, params))

    def cypher_read(self, cypher: str, params: dict | None = None, limit: int = 200) -> dict:
        """Read-only exploration: keyword guard + always-rolled-back transaction."""
        m = _WRITE_KEYWORDS.search(cypher)
        if m:
            return Refusal("write keyword rejected in read-only query", keyword=m.group(1).upper()).as_dict()
        try:
            rows = self.read(lambda tx: tx.run(cypher, params))
        except relate.Error as e:  # syntax / semantic errors come back as a structured refusal
            return Refusal("query failed", error=str(e).strip()).as_dict()
        return {"ok": True, "rows": [_plain(r) for r in rows[:limit]], "truncated": len(rows) > limit}


def _plain(v):
    """Make Relate values JSON-friendly."""
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    return str(v)
