import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.rag import Document, TfidfIndex, chunk_text, tokenize  # noqa: E402
from backend.service import ChatService  # noqa: E402

DOCS = [
    Document("deploy", "Deployment", "Deploy with Docker or GitHub Pages for free hosting.", tags=["docker"]),
    Document("cats", "Cats", "Cats sleep for long hours and enjoy warm sunny places."),
    Document("rag", "Retrieval", "TF-IDF retrieval ranks documents by cosine similarity of term vectors."),
]


def test_tokenize_drops_stopwords():
    assert tokenize("What is TF-IDF retrieval?") == ["tf-idf", "retrieval"]


def test_chunking_overlaps_and_covers():
    text = " ".join(f"Sentence number {i} about systems." for i in range(80))
    chunks = chunk_text(text, max_chars=300, overlap=60)
    assert len(chunks) > 3 and all(len(c) <= 320 for c in chunks)
    assert chunk_text("") == [] and chunk_text("short") == ["short"]


def test_search_ranks_relevant_document_first():
    hits = TfidfIndex(DOCS).search("how do I deploy with docker")
    assert hits and hits[0].document.id == "deploy" and hits[0].score > 0


def test_search_unknown_topic_returns_nothing_strong():
    hits = TfidfIndex(DOCS).search("quantum chromodynamics lattice gauge")
    assert not hits or hits[0].score < 0.08


def test_add_document_reindexes():
    index = TfidfIndex(DOCS)
    index.add(Document("rust", "Rust", "Rust ownership prevents data races at compile time."))
    assert index.search("rust ownership data races")[0].document.id == "rust"


def test_service_answers_with_citations():
    result = ChatService().answer("How do I deploy this with Docker?")
    assert result["mode"] == "extractive"
    assert result["sources"] and "Sources" in result["answer"]
    assert result["confidence"] > 0.08


def test_service_refuses_to_hallucinate():
    result = ChatService().answer("What is the capital of Atlantis under the ocean?")
    assert result["intent"] == "clarify"  # asks instead of guessing


def test_service_greeting_and_empty():
    svc = ChatService()
    assert "Hello" in svc.answer("hello")["answer"]
    assert "suggested prompts" in svc.answer("  ")["answer"]


def test_service_ingest_then_answer():
    svc = ChatService(DOCS)
    svc.add_document(Document("go", "Go services", "Go goroutines make concurrent network services simple."))
    assert svc.answer("Tell me about Go goroutines concurrency")["sources"][0]["id"] == "go"
