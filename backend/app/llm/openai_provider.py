"""OpenAI-backed implementation of CounselorModel."""

import json
import logging

from openai import OpenAI
from pydantic import ValidationError

from app import prompts
from app.config import Settings
from app.llm.base import Chunk
from app.schemas import Intent, StudentProfile

log = logging.getLogger(__name__)

EMBEDDING_DIMS = {
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
}
VALID_INTENTS: set[str] = {"question", "apply", "smalltalk", "off_topic"}
HISTORY_TURNS = 6


def _recent(history: list[dict]) -> list[dict]:
    return [{"role": m["role"], "content": m["content"]} for m in history[-HISTORY_TURNS:]]


class OpenAIModel:
    def __init__(self, settings: Settings):
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not set. Set it, or use LLM_PROVIDER=fake.")
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model
        self.embedding_model = settings.openai_embedding_model
        self.embedding_dim = EMBEDDING_DIMS.get(self.embedding_model, 1536)

    # -- helpers ---------------------------------------------------------

    def _json(self, system: str, message: str, history: list[dict]) -> dict:
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                *_recent(history),
                {"role": "user", "content": message},
            ],
        )
        try:
            return json.loads(response.choices[0].message.content or "{}")
        except json.JSONDecodeError:
            log.warning("Model returned invalid JSON")
            return {}

    def _text(self, system: str, message: str, history: list[dict]) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system},
                *_recent(history),
                {"role": "user", "content": message},
            ],
        )
        return (response.choices[0].message.content or "").strip()

    # -- CounselorModel --------------------------------------------------

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), 100):
            batch = texts[start : start + 100]
            response = self.client.embeddings.create(model=self.embedding_model, input=batch)
            vectors.extend(item.embedding for item in response.data)
        return vectors

    def extract_profile(self, message: str, history: list[dict]) -> StudentProfile:
        data = self._json(prompts.PROFILE_EXTRACTION, message, history)
        try:
            return StudentProfile(**{k: v for k, v in data.items() if v is not None})
        except ValidationError as exc:
            # A bad field from the model should never break the conversation.
            log.warning("Discarding invalid profile extraction: %s", exc)
            return StudentProfile()

    def classify_intent(self, message: str, history: list[dict]) -> Intent:
        intent = self._json(prompts.INTENT_CLASSIFICATION, message, history).get("intent")
        return intent if intent in VALID_INTENTS else "question"

    def answer(
        self,
        question: str,
        chunks: list[Chunk],
        profile: StudentProfile,
        follow_up: str | None,
        history: list[dict],
    ) -> str:
        context = "\n\n".join(f"[{i}] {c.title}\n{c.text}" for i, c in enumerate(chunks, 1))
        follow_up_rule = prompts.FOLLOW_UP_RULE.format(question=follow_up) if follow_up else ""
        system = prompts.ANSWER.format(
            follow_up_rule=follow_up_rule,
            profile=profile.model_dump_json(exclude_none=True),
            context=context,
        )
        return self._text(system, question, history)

    def direct_reply(self, message: str, intent: Intent, follow_up: str | None) -> str:
        kind = "off topic" if intent == "off_topic" else "small talk or personal details"
        follow_up_rule = prompts.FOLLOW_UP_RULE.format(question=follow_up) if follow_up else ""
        system = prompts.DIRECT_REPLY.format(kind=kind, follow_up_rule=follow_up_rule)
        return self._text(system, message, [])
