import json
import logging
import os
from collections import OrderedDict
from collections.abc import Iterator
from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import llm
from .chunking import split_document
from .limits import RateLimiter
from .store import DocumentStore

MAX_FILE_BYTES = 10 * 1024 * 1024
# These keep memory use within a small free server.
MAX_CHUNKS = 400
MAX_SESSIONS = 15
STATIC_DIR = Path(__file__).parent.parent / "static"

log = logging.getLogger("docuquery")
limiter = RateLimiter(per_minute=10, per_day=200)
app = FastAPI(title="DocuQuery AI")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("ALLOWED_ORIGIN", "http://localhost:3000")],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

# Each browser gets its own store. The oldest is dropped when the limit is reached.
sessions: OrderedDict[str, DocumentStore] = OrderedDict()


def check_limit() -> None:
    if not limiter.allow():
        raise HTTPException(429, "The demo is busy. Wait a minute and try again.")


def get_store(session_id: str) -> DocumentStore:
    store = sessions.setdefault(session_id, DocumentStore())
    sessions.move_to_end(session_id)
    while len(sessions) > MAX_SESSIONS:
        sessions.popitem(last=False)
    return store


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/documents")
def upload(file: UploadFile = File(...), x_session_id: str = Header(min_length=16, max_length=64)):
    data = file.file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(413, "Files must be 10 MB or smaller.")
    store = get_store(x_session_id)
    name = file.filename or "document"
    if name in store.sources:
        raise HTTPException(409, f"{name} is already uploaded.")
    try:
        chunks = split_document(name, data)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except Exception as error:
        raise HTTPException(400, "This file could not be read.") from error
    if len(store.chunks) + len(chunks) > MAX_CHUNKS:
        raise HTTPException(413, "This session has too much text. Clear it and try fewer files.")
    check_limit()
    try:
        store.add(chunks, llm.embed)
    except Exception as error:
        log.exception("Embedding failed")
        raise HTTPException(502, "The AI service is unavailable. Try again shortly.") from error
    return {"sources": store.sources, "chunks": len(store.chunks)}


@app.delete("/documents")
def clear(x_session_id: str = Header(min_length=16, max_length=64)):
    sessions.pop(x_session_id, None)
    return {"sources": [], "chunks": 0}


def answer_events(question: str, store: DocumentStore) -> Iterator[str]:
    """One JSON object per line: citations first, then text, then done or error."""

    def line(event: dict) -> str:
        return json.dumps(event) + "\n"

    try:
        chunks = [chunk for chunk, _ in store.search(question, llm.embed)]
        citations = [
            {"number": number, "source": chunk.source, "page": chunk.page, "excerpt": chunk.text[:240]}
            for number, chunk in enumerate(chunks, start=1)
        ]
        yield line({"type": "citations", "citations": citations})
        for text in llm.stream_answer(question, chunks):
            yield line({"type": "text", "text": text})
        yield line({"type": "done"})
    except Exception:
        log.exception("Answer failed")
        yield line({"type": "error", "message": "The AI service is unavailable. Try again shortly."})


@app.post("/ask")
def ask(body: Question, x_session_id: str = Header(min_length=16, max_length=64)):
    store = sessions.get(x_session_id)
    if store is None or not store.chunks:
        raise HTTPException(400, "Upload a document first.")
    check_limit()
    return StreamingResponse(answer_events(body.question, store), media_type="application/x-ndjson")


# In the Docker image, the built website is served from the same address as the API.
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True))
