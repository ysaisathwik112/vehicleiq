"""RAG: parse -> chunk -> embed -> vector store -> retrieve -> rerank. Dependency-free lexical embedder by default."""
from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

_TOK = re.compile(r"[a-z0-9]+")
MIN_SCORE = 0.12  # below this, retrieval counts as "no evidence"


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashingEmbedder:
    """Signed feature hashing (unigrams + bigrams), L2-normalised. Deterministic and offline."""
    def __init__(self, dim: int = 1024):
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            v = [0.0] * self.dim; toks = _TOK.findall(t.lower())
            for tok in toks + [a + "_" + b for a, b in zip(toks, toks[1:], strict=False)]:
                h = int(hashlib.md5(tok.encode(), usedforsecurity=False).hexdigest(), 16)
                v[h % self.dim] += 1.0 if (h >> 64) & 1 else -1.0
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out


@dataclass(frozen=True, slots=True)
class Chunk:
    doc: str
    text: str
    idx: int


def chunk_text(text: str, size: int = 400, overlap: int = 60) -> list[str]:
    words, out, step = text.split(), [], max(1, size - overlap)
    for i in range(0, len(words), step):
        out.append(" ".join(words[i:i + size]))
        if i + size >= len(words):
            break
    return out


class RagIndex:
    def __init__(self, embedder: Embedder | None = None):
        self.emb = embedder or HashingEmbedder()
        self.vecs: list[list[float]] = []; self.chunks: list[Chunk] = []

    def add_text(self, doc: str, text: str) -> int:
        cs = [Chunk(doc, t, i) for i, t in enumerate(chunk_text(text))]
        self.vecs += self.emb.embed([c.text for c in cs]); self.chunks += cs
        return len(cs)

    def ingest_dir(self, d: str | Path) -> int:
        return sum(self.add_text(p.name, p.read_text(encoding="utf-8", errors="ignore")) for p in sorted(Path(d).rglob("*")) if p.suffix.lower() in {".md", ".txt"})

    def retrieve(self, q: str, k: int = 3, fetch: int = 8) -> list[tuple[float, Chunk]]:
        if not self.chunks:
            return []
        qv = self.emb.embed([q])[0]
        cand = sorted(((sum(a * b for a, b in zip(qv, v, strict=True)), c) for v, c in zip(self.vecs, self.chunks, strict=True)), key=lambda x: -x[0])[:fetch]
        qt = set(_TOK.findall(q.lower()))
        rer = [(0.6 * s + 0.4 * len(qt & set(_TOK.findall(c.text.lower()))) / (len(qt) or 1), c) for s, c in cand]
        return [(s, c) for s, c in sorted(rer, key=lambda x: -x[0])[:k] if s >= MIN_SCORE]
