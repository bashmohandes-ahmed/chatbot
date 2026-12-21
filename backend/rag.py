"""Dependency-free TF-IDF retrieval engine.

No external API key, no scikit-learn: tokenisation, IDF, cosine
similarity and chunking are implemented with the standard library so
the chatbot runs anywhere Python 3.10+ runs, and its tests never
need a network or a heavy ML stack.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

_TOKEN = re.compile(r"[a-z0-9][a-z0-9_+\-.]*|[\u0600-\u06ff]+", re.I)
STOPWORDS = frozenset(
    "a an the is are was were be been being to of in on for with and or "
    "what how why when where who which can you i me my we our it this that "
    "do does did please tell explain give".split()
)


def tokenize(text: str) -> list[str]:
    from .intents import normalize  # Arabic-aware normalisation, shared with intents
    return [t for t in _TOKEN.findall(normalize(text)) if t not in STOPWORDS and len(t) > 1]


def chunk_text(text: str, max_chars: int = 700, overlap: int = 120) -> list[str]:
    """Split a document into overlapping chunks on paragraph/sentence seams."""
    text = re.sub(r"\s+", " ", (text or "").strip())
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    chunks, start = [], 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            cut = max(text.rfind(". ", start, end), text.rfind(" ", start, end))
            if cut > start + max_chars // 2:
                end = cut + 1
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [c for c in chunks if c]


@dataclass
class Document:
    id: str
    title: str
    text: str
    source: str = "knowledge-base"
    tags: list[str] = field(default_factory=list)


@dataclass
class Hit:
    document: Document
    chunk: str
    score: float

    def as_dict(self) -> dict:
        return {
            "id": self.document.id,
            "title": self.document.title,
            "source": self.document.source,
            "score": round(self.score, 4),
            "excerpt": self.chunk[:320],
        }


class TfidfIndex:
    """In-memory TF-IDF index over document chunks."""

    def __init__(self, documents: list[Document] | None = None):
        self._chunks: list[tuple[Document, str]] = []
        self._vectors: list[dict[str, float]] = []
        self._idf: dict[str, float] = {}
        if documents:
            self.build(documents)

    def build(self, documents: list[Document]) -> None:
        self._chunks = []
        for doc in documents:
            # Title/tags are repeated so topical queries match strongly.
            enriched = f"{doc.title}. {' '.join(doc.tags)}. {doc.text}"
            for chunk in chunk_text(enriched):
                self._chunks.append((doc, chunk))
        n = max(len(self._chunks), 1)
        df: Counter[str] = Counter()
        tokenised = []
        for _, chunk in self._chunks:
            toks = tokenize(chunk)
            tokenised.append(toks)
            df.update(set(toks))
        self._idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in df.items()}
        self._vectors = [self._vectorise(toks) for toks in tokenised]

    def _vectorise(self, toks: list[str]) -> dict[str, float]:
        if not toks:
            return {}
        counts = Counter(toks)
        vec = {t: (1 + math.log(c)) * self._idf.get(t, 1.0) for t, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    def add(self, document: Document) -> None:
        docs = [d for d, _ in self._chunks]
        seen, unique = set(), []
        for d in docs + [document]:
            if d.id not in seen:
                seen.add(d.id)
                unique.append(d)
        self.build(unique)

    @property
    def size(self) -> int:
        return len(self._chunks)

    def search(self, query: str, top_k: int = 4, min_score: float = 0.03) -> list[Hit]:
        qvec = self._vectorise(tokenize(query))
        if not qvec or not self._vectors:
            return []
        scored = []
        for (doc, chunk), vec in zip(self._chunks, self._vectors):
            score = sum(w * vec.get(t, 0.0) for t, w in qvec.items())
            if score >= min_score:
                scored.append(Hit(doc, chunk, score))
        scored.sort(key=lambda h: h.score, reverse=True)
        # One hit per document keeps citations diverse.
        out, seen = [], set()
        for hit in scored:
            if hit.document.id in seen:
                continue
            seen.add(hit.document.id)
            out.append(hit)
            if len(out) >= top_k:
                break
        return out
