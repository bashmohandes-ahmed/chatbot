"""Chat service: retrieval + grounded answer composition.

Default mode is fully local/extractive (no API key). If LLM_API_KEY
is set, an OpenAI-compatible endpoint composes the answer from the
retrieved passages; any LLM failure falls back to extractive mode.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

from .rag import Document, Hit, TfidfIndex

DATA = Path(__file__).resolve().parent.parent / "data" / "knowledge.json"

GREETINGS = {"hi", "hello", "hey", "salam", "hola", "yo"}


def load_documents(path: Path = DATA) -> list[Document]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Document(**item) for item in raw]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 25]


class ChatService:
    def __init__(self, documents: list[Document] | None = None):
        self.index = TfidfIndex(documents if documents is not None else load_documents())

    # -- retrieval -----------------------------------------------------
    def search(self, query: str, top_k: int = 4) -> list[Hit]:
        return self.index.search(query, top_k=top_k)

    def add_document(self, doc: Document) -> int:
        self.index.add(doc)
        return self.index.size

    # -- answering -----------------------------------------------------
    def answer(self, message: str, history: list[dict] | None = None) -> dict:
        message = (message or "").strip()
        if not message:
            return self._reply("Ask me something — try one of the suggested prompts.", [], 0.0)
        if message.lower().strip("!?. ") in GREETINGS:
            return self._reply(
                "Hello! I answer from a local knowledge base with **cited sources** — "
                "no API key needed. Ask about the architecture, deployment, adding "
                "documents, or the optional LLM mode.",
                [], 1.0,
            )
        hits = self.search(message)
        if not hits or hits[0].score < 0.08:
            return self._reply(
                "I could not find that in my knowledge base, so I will not guess. "
                "Try rephrasing, or add a document on the topic via `POST /api/documents`.",
                hits, hits[0].score if hits else 0.0,
            )
        llm_text = self._try_llm(message, hits, history or [])
        text = llm_text or self._extractive(message, hits)
        return self._reply(text, hits, hits[0].score, mode="llm" if llm_text else "extractive")

    @staticmethod
    def _reply(text: str, hits: list[Hit], confidence: float, mode: str = "extractive") -> dict:
        return {
            "answer": text,
            "mode": mode,
            "confidence": round(confidence, 4),
            "sources": [h.as_dict() for h in hits],
        }

    @staticmethod
    def _extractive(message: str, hits: list[Hit]) -> str:
        query_terms = set(re.findall(r"[a-z0-9]+", message.lower()))
        picked: list[str] = []
        for hit in hits[:3]:
            ranked = sorted(
                _sentences(hit.document.text),
                key=lambda s: len(query_terms & set(re.findall(r"[a-z0-9]+", s.lower()))),
                reverse=True,
            )
            for sentence in ranked[:2]:
                if sentence not in picked:
                    picked.append(sentence)
            if len(picked) >= 4:
                break
        body = " ".join(picked[:4])
        citations = "\n".join(
            f"- **{h.document.title}** (`{h.document.source}`, relevance {h.score:.2f})" for h in hits[:3]
        )
        return f"{body}\n\n**Sources**\n{citations}"

    def _try_llm(self, message: str, hits: list[Hit], history: list[dict]) -> str | None:
        key = os.environ.get("LLM_API_KEY")
        if not key:
            return None
        base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
        context = "\n\n".join(f"[{h.document.title}] {h.chunk}" for h in hits)
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "Answer only from the context. Cite document titles. If unsure, say so."},
                {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {message}"},
            ],
            "temperature": 0.2,
        }
        try:
            req = urllib.request.Request(
                f"{base}/chat/completions",
                data=json.dumps(payload).encode(),
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 (operator-configured URL)
                data = json.loads(resp.read())
            return data["choices"][0]["message"]["content"].strip() or None
        except Exception:
            return None  # graceful degradation to extractive mode
