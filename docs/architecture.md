# Architecture notes

## Why TF-IDF instead of embeddings?
Embeddings need a model download or a paid API. TF-IDF is transparent (you can see exactly
why a document ranked), runs offline in milliseconds for thousands of chunks, and has zero
dependencies — the right default for a self-hosted document chatbot. The `TfidfIndex`
interface (`build`, `add`, `search`) is small enough to swap for a vector store later
without touching the service or API layers.

## Answer composition
Extractive mode ranks sentences inside the top retrieved documents by query-term overlap
and cites every source with its relevance score. If the best score is below threshold the
bot declines rather than guessing. Optional LLM mode keeps the same retrieval and only
changes composition, so grounding is preserved either way; failures degrade gracefully.

## Frontend duality
The UI probes `/api/health` once. On success it streams from `/api/chat/stream` (SSE);
otherwise it uses an embedded JavaScript port of the same TF-IDF algorithm over a mirrored
knowledge base. That keeps the GitHub Pages demo genuinely functional instead of a mockup,
at the cost of keeping the seed knowledge in two places (`data/knowledge.json` and
`assets/app.js`) — acceptable for a demo corpus, and documented here so it is a choice,
not an accident.

## Security
All user/model text is HTML-escaped before markdown-lite formatting; links are restricted
to `http(s)`. Conversation history never leaves the browser. The backend validates input
sizes with Pydantic and caps ingestion payloads.
