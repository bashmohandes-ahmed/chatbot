"""FastAPI backend: chat, SSE streaming, search, ingestion, static UI.

Run:  uvicorn backend.app:app --reload --port 8000
Docs: http://localhost:8000/docs
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .rag import Document
from .service import ChatService

ROOT = Path(__file__).resolve().parent.parent
service = ChatService()

app = FastAPI(title="Chatbot API", version="2.0.0",
              description="RAG document Q&A with TF-IDF retrieval. No API key required.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[dict] = Field(default_factory=list, max_length=20)


class DocumentIn(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=10, max_length=100_000)
    source: str = "api"
    tags: list[str] = Field(default_factory=list, max_length=20)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "chunks_indexed": service.index.size, "version": app.version}


@app.post("/api/chat")
def chat(req: ChatRequest) -> dict:
    return service.answer(req.message, req.history)


@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    result = service.answer(req.message, req.history)

    async def events():
        for token in result["answer"].split(" "):
            yield f"data: {json.dumps({'token': token + ' '})}\n\n"
            await asyncio.sleep(0.012)
        yield f"data: {json.dumps({'done': True, 'sources': result['sources'], 'mode': result['mode'], 'confidence': result['confidence'], 'intent': result.get('intent'), 'action': result.get('action')})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@app.get("/api/search")
def search(q: str, top_k: int = 4) -> dict:
    if not q.strip():
        raise HTTPException(422, "q must not be empty")
    return {"query": q, "results": [h.as_dict() for h in service.search(q, top_k=min(top_k, 10))]}


@app.post("/api/documents", status_code=201)
def add_document(doc: DocumentIn) -> dict:
    size = service.add_document(Document(**doc.model_dump()))
    return {"indexed": doc.id, "chunks_indexed": size}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(ROOT / "index.html")


app.mount("/assets", StaticFiles(directory=ROOT / "assets"), name="assets")
