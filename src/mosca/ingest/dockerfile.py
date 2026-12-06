"""Parse Dockerfile FROM lines: the final stage decides the runtime TLS stack.

For static binaries (distroless/static, scratch) the TLS stack is compiled in, so
the builder stage's toolchain (e.g. golang:1.27.4) decides it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .services import RAW

_FROM = re.compile(r"^FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?", re.I)


@dataclass(frozen=True)
class ImageRef:
    raw: str
    repo: str          # e.g. docker.io/library/golang
    name: str          # e.g. golang
    tag: str           # e.g. 1.27.4-bookworm
    digest: str | None

    @classmethod
    def parse(cls, ref: str) -> "ImageRef":
        digest = None
        if "@" in ref:
            ref, digest = ref.split("@", 1)
        tag = "latest"
        last = ref.rsplit("/", 1)[-1]
        if ":" in last:
            ref, tag = ref.rsplit(":", 1)
        return cls(ref + (":" + tag) + (("@" + digest) if digest else ""), ref, ref.rsplit("/", 1)[-1], tag, digest)


@dataclass(frozen=True)
class Stages:
    final: ImageRef
    final_line: int
    builder: ImageRef | None   # first external (non-stage-alias) FROM, if different from final
    builder_line: int
    source: str


def parse(dockerfile: str) -> Stages:
    """Parse a vendored Dockerfile (path relative to data/raw/otel-demo)."""
    path = RAW / dockerfile
    aliases: dict[str, tuple[ImageRef, int]] = {}
    froms: list[tuple[ImageRef, int]] = []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        m = _FROM.match(line.strip())
        if not m:
            continue
        ref, alias = m.group(1), m.group(2)
        img = aliases[ref] if ref in aliases else (ImageRef.parse(ref), i)
        froms.append(img)
        if alias:
            aliases[alias] = img
    if not froms:
        raise ValueError(f"no FROM in {dockerfile}")
    final, final_line = froms[-1]
    builder = next(((im, ln) for im, ln in froms if im.name in _TOOLCHAINS), (None, 0))
    return Stages(final, final_line, builder[0], builder[1], f"data/raw/otel-demo/{dockerfile}")


_TOOLCHAINS = {"golang", "rust", "gradle", "sdk", "eclipse-temurin", "node", "composer"}


def image_ref(image: str) -> ImageRef:
    return ImageRef.parse(image)
