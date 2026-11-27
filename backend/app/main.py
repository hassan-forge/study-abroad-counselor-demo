"""HTTP API for the counselor."""

import json
import logging
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.config import Settings, get_settings
from app.counselor import Counselor
from app.schemas import ChatRequest, ChatResponse

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def get_counselor(request: Request) -> Counselor:
    return request.app.state.counselor


CounselorDep = Annotated[Counselor, Depends(get_counselor)]


def create_app(settings: Settings | None = None, counselor: Counselor | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.counselor = counselor or Counselor(settings)
        yield

    app = FastAPI(
        title="Study-Abroad AI Counselor",
        description="Multi-agent RAG counselor: LangGraph, Qdrant and FastAPI.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    def require_admin(x_admin_token: Annotated[str | None, Header()] = None) -> None:
        if not settings.admin_token:
            raise HTTPException(404)
        if x_admin_token != settings.admin_token:
            raise HTTPException(401, "Invalid admin token")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "provider": settings.llm_provider}

    @app.post("/chat", response_model=ChatResponse)
    def chat(body: ChatRequest, counselor: CounselorDep) -> ChatResponse:
        return counselor.chat(body.message, body.session_id)

    @app.post("/chat/stream")
    def chat_stream(body: ChatRequest, counselor: CounselorDep):
        """Server-sent events: one `step` event per agent, then a `final` event."""

        def events() -> Iterator[str]:
            for event in counselor.stream(body.message, body.session_id):
                yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"

        return StreamingResponse(events(), media_type="text/event-stream")

    @app.get("/admin/leads", dependencies=[Depends(require_admin)])
    def list_leads(counselor: CounselorDep, status: str | None = None):
        return counselor.leads.list(status)

    @app.post("/admin/reindex", dependencies=[Depends(require_admin)])
    def reindex(counselor: CounselorDep) -> dict:
        count = counselor.knowledge.ingest_directory(settings, recreate=True)
        return {"chunks": count}

    return app


app = create_app()
