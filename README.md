# Chatbot — RAG Document Q&A

A production-shaped chatbot that answers questions **from your documents, with citations** —
and needs **no external API key**. Retrieval is a dependency-free TF-IDF engine written from
scratch; the interface is a premium dark chat UI that also runs standalone on GitHub Pages.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688) ![No API key](https://img.shields.io/badge/API%20key-not%20required-success) ![License](https://img.shields.io/badge/License-MIT-green)

## Highlights

- **RAG without the bill** — documents are chunked, TF-IDF indexed and retrieved by cosine
  similarity; answers are composed extractively and **cite their sources** with relevance scores.
- **Honest by design** — low retrieval confidence produces an explicit "not in my knowledge
  base" instead of a hallucination.
- **Premium chat UI** — dark glassmorphism theme, streaming typing effect, markdown-lite
  rendering (XSS-safe), suggested prompts, conversation history sidebar (localStorage),
  copy/export, fully responsive with a mobile drawer.
- **Two run modes, one codebase**
  - *Demo mode:* static files only — an embedded JavaScript TF-IDF engine mirrors the backend,
    so GitHub Pages hosting works with zero infrastructure.
  - *Live mode:* FastAPI backend serves the same UI and streams tokens over SSE; the UI
    auto-detects it via `/api/health`.
- **Optional LLM** — set `LLM_API_KEY` (+ `LLM_BASE_URL`, `LLM_MODEL`) for any
  OpenAI-compatible model to compose answers from retrieved passages, with automatic
  fallback to extractive mode on failure.

## Quick start

```bash
# Full stack (UI + API on http://localhost:8000, docs at /docs)
pip install -r requirements.txt
uvicorn backend.app:app --reload --port 8000

# Demo only — no install at all
python -m http.server 8000   # or just open index.html
```

```bash
# Docker
docker build -t chatbot . && docker run -p 8000:8000 chatbot
```

## API

| Endpoint | Description |
|---|---|
| `GET /api/health` | Status + indexed chunk count |
| `POST /api/chat` | `{message, history}` → answer, sources, confidence, mode |
| `POST /api/chat/stream` | Same, streamed token-by-token over SSE |
| `GET /api/search?q=…&top_k=4` | Raw retrieval results |
| `POST /api/documents` | Ingest `{id, title, text, source, tags}` — chunked & indexed instantly |

## Add your knowledge

Edit [`data/knowledge.json`](data/knowledge.json) and restart, or ingest at runtime:

```bash
curl -X POST localhost:8000/api/documents -H 'Content-Type: application/json' -d '{
  "id": "returns", "title": "Returns policy",
  "text": "Items can be returned within 30 days with a receipt…",
  "tags": ["returns", "refund"]}'
```

## Architecture

```
index.html + assets/        Dependency-free UI; JS TF-IDF engine for demo mode
backend/rag.py              Tokeniser, chunker, TF-IDF index, cosine search (stdlib only)
backend/service.py          Grounded answer composition; optional LLM with fallback
backend/app.py              FastAPI: chat, SSE streaming, search, ingestion, static UI
data/knowledge.json         Seed knowledge base (swap in your own documents)
tests/                      Retrieval, service and frontend-contract tests
```

See [`docs/architecture.md`](docs/architecture.md) for design notes and trade-offs.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

The core test suite needs no network and no ML stack — the retrieval engine is pure
standard-library Python.

## Deploy to GitHub Pages

Push this repository and enable **Settings → Pages → Deploy from branch (root)**.
The demo engine answers immediately; no build step, no secrets.

## License

[MIT](LICENSE) © Ahmed Farag


## Understands any reply — and acts

Arabic dialect, Arabizi, typos (fuzzy matching), synonyms and context
follow-ups ("و بكام؟", "tell me more", "open it") are understood in both
the browser demo (`assets/engine.js`) and the backend
(`backend/intents.py`), with clarifying questions instead of dead ends.

Commands actually **do** things: `open github` / `افتح الأوتيل`,
`compose email` / `اكتب إيميل`, `copy email`, `download CV`,
`احسب 15*40`, `what time is it`, `search projects game`,
`dark mode` / `الوضع النهاري`, `clear chat`, `export chat`,
`اتكلم عربي` / `speak english`.
