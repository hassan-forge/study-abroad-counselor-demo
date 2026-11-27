"""The service layer: build every component once and run conversation turns."""

import uuid
from collections.abc import Iterator
from datetime import date

from app.agents.graph import build_graph
from app.agents.nodes import CounselorAgents
from app.config import Settings
from app.leads.scoring import assess
from app.leads.store import LeadStore
from app.llm import build_model
from app.llm.base import CounselorModel
from app.rag.store import KnowledgeStore, build_client
from app.schemas import ChatResponse, LeadAssessment, Source, StudentProfile

# What the UI shows while each agent is working.
STEP_LABELS = {
    "extract_profile": "Reading your details",
    "classify_intent": "Understanding the question",
    "retrieve": "Searching the knowledge base",
    "answer": "Writing a grounded answer",
    "direct_reply": "Writing a reply",
    "qualify": "Updating your lead score",
    "handoff": "Passing you to a counselor",
}


class Counselor:
    def __init__(
        self,
        settings: Settings,
        model: CounselorModel | None = None,
        today: date | None = None,
    ):
        self.settings = settings
        self.model = model or build_model(settings)
        self.knowledge = KnowledgeStore(
            build_client(settings), self.model, settings.qdrant_collection
        )
        self.leads = LeadStore(settings.leads_db_path, settings.crm_webhook_url)
        if settings.auto_ingest and self.knowledge.is_empty():
            self.knowledge.ingest_directory(settings)
        agents = CounselorAgents(self.model, self.knowledge, self.leads, settings, today)
        self.graph = build_graph(agents)

    def stream(self, message: str, session_id: str | None = None) -> Iterator[dict]:
        """Yield one event per finished agent, then a final event with the result."""
        session_id = session_id or str(uuid.uuid4())
        config = {"configurable": {"thread_id": session_id}}
        turn = {"session_id": session_id, "messages": [{"role": "user", "content": message}]}

        steps: list[str] = []
        for update in self.graph.stream(turn, config, stream_mode="updates"):
            for node in update:
                if node in STEP_LABELS:
                    steps.append(node)
                    yield {"type": "step", "node": node, "label": STEP_LABELS[node]}

        state = self.graph.get_state(config).values
        yield {"type": "final", "data": self._response(session_id, state, steps).model_dump()}

    def chat(self, message: str, session_id: str | None = None) -> ChatResponse:
        final = [e for e in self.stream(message, session_id) if e["type"] == "final"][-1]
        return ChatResponse(**final["data"])

    def _response(self, session_id: str, state: dict, steps: list[str]) -> ChatResponse:
        profile = StudentProfile(**(state.get("profile") or {}))
        lead = state.get("lead") or assess(profile).model_dump()
        sources = [
            Source(id=i, title=h["title"], file=h["file"], score=round(h["score"], 3))
            for i, h in enumerate(state.get("hits") or [], 1)
        ]
        return ChatResponse(
            session_id=session_id,
            reply=state.get("reply", ""),
            intent=state.get("intent", "question"),
            sources=sources,
            profile=profile,
            lead=LeadAssessment(**lead),
            handed_off=bool(state.get("handed_off")),
            steps=steps,
        )
