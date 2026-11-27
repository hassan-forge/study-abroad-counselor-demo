"""The model interface the agents depend on.

Agents never call OpenAI directly. They call these five methods, so the whole
graph can run against a deterministic fake in tests and CI, and the provider
can be swapped without touching agent code.
"""

from typing import Protocol

from app.schemas import Intent, StudentProfile


class Chunk(Protocol):
    title: str
    text: str


class CounselorModel(Protocol):
    embedding_dim: int

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per text."""

    def extract_profile(self, message: str, history: list[dict]) -> StudentProfile:
        """Pull any student details stated in the latest message."""

    def classify_intent(self, message: str, history: list[dict]) -> Intent:
        """Decide what kind of message this is."""

    def answer(
        self,
        question: str,
        chunks: list[Chunk],
        profile: StudentProfile,
        follow_up: str | None,
        history: list[dict],
    ) -> str:
        """Write a grounded answer using only the numbered chunks."""

    def direct_reply(self, message: str, intent: Intent, follow_up: str | None) -> str:
        """Reply to small talk or off-topic messages without retrieval."""
