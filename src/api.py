"""Phase 7: HTTP API around the RAG system.

Run:  uvicorn api:app --app-dir src
Then: http://localhost:8000/docs   (interactive documentation)
"""
import threading
from contextlib import asynccontextmanager

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

import config
import rag
import support

_lock = threading.Lock()  # one question at a time: the local models share the same memory


@asynccontextmanager
async def lifespan(app):
    rag.retrieve("warm up")  # load the models and indexes before the first request
    if config.CHECK_SUPPORT:
        support.support_score(["warm up"], "warm up")
    yield


app = FastAPI(title="Evidence-based Weight Loss RAG", lifespan=lifespan)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=config.MAX_QUESTION_CHARS)


class Source(BaseModel):
    n: int
    title: str
    year: int
    url: str


class Answer(BaseModel):
    answer: str
    sources: list[Source]
    refused: str | None
    unconfirmed: list[str] = []  # sentences the support check could not match to their source
    disclaimer: str


@app.get("/health")
def health():
    try:
        requests.get(f"{config.OLLAMA_URL}/api/version", timeout=3).raise_for_status()
    except requests.RequestException:
        raise HTTPException(503, "Ollama is not reachable")
    return {"status": "ok"}


@app.post("/ask", response_model=Answer)
def ask(body: Question):
    try:
        with _lock:
            return rag.answer(body.question)
    except requests.RequestException:
        raise HTTPException(503, "The language model (Ollama) is not reachable. Is 'ollama serve' running?")
