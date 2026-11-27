"""Deterministic, offline stand-in for the OpenAI provider.

Used by the test suite and CI, and handy for running the whole stack without an
API key. It uses hashing for embeddings and regular expressions for extraction,
so answers are rough, but every code path in the graph is exercised for real.
"""

import hashlib
import math
import re

from app.countries import detect_countries
from app.leads.scoring import MONTHS
from app.llm.base import Chunk
from app.schemas import Intent, StudentProfile

STOPWORDS = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "was",
    "to",
    "of",
    "in",
    "on",
    "for",
    "and",
    "or",
    "i",
    "me",
    "my",
    "you",
    "your",
    "it",
    "do",
    "does",
    "can",
    "what",
    "how",
    "which",
    "with",
    "be",
    "at",
    "by",
    "from",
    "as",
    "this",
    "that",
    "want",
    "would",
    "like",
    "about",
    "there",
}

LEVEL_PATTERNS = {
    "phd": r"\b(phd|ph\.d|doctorate|doctoral)\b",
    "masters": r"\b(masters?|master's|msc|ms|mba|ma|postgrad\w*)\b",
    "bachelors": r"\b(bachelors?|bachelor's|bsc|bs|ba|undergrad\w*)\b",
    "foundation": r"\bfoundation\b",
}
FIELDS = [
    "computer science",
    "data science",
    "artificial intelligence",
    "software engineering",
    "business",
    "finance",
    "accounting",
    "marketing",
    "engineering",
    "medicine",
    "nursing",
    "law",
    "psychology",
    "economics",
    "public health",
    "architecture",
    "biotechnology",
]
TO_USD = {"usd": 1.0, "$": 1.0, "gbp": 1.27, "£": 1.27, "eur": 1.08, "€": 1.08, "pkr": 1 / 280}
DOMAIN_WORDS = re.compile(
    r"\b(stud\w*|universit\w*|college|visa|scholarship\w*|ielts|toefl|pte|duolingo|fees?|"
    r"tuition|cost\w*|intake|admission\w*|apply|application|masters?|bachelors?|phd|degree|"
    r"course|program\w*|work|uk|usa|canada|australia|germany|document\w*|budget)\b"
)
FIRST_PERSON = re.compile(r"\b(i|i'm|im|i am|my|me|we|our)\b")


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w for w in words if w not in STOPWORDS and len(w) > 1]


def _bucket(token: str, dim: int) -> int:
    return int(hashlib.md5(token.encode()).hexdigest(), 16) % dim


class FakeModel:
    embedding_dim = 384

    # -- embeddings ------------------------------------------------------

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vec = [0.0] * self.embedding_dim
            tokens = _tokens(text)
            for tok in tokens:
                vec[_bucket(tok, self.embedding_dim)] += 1.0
            for a, b in zip(tokens, tokens[1:], strict=False):
                vec[_bucket(f"{a}_{b}", self.embedding_dim)] += 0.5
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors

    # -- extraction ------------------------------------------------------

    def extract_profile(self, message: str, history: list[dict]) -> StudentProfile:
        text = message.lower()
        found: dict = {}

        if FIRST_PERSON.search(text):
            found["destinations"] = detect_countries(text)
            for level, pat in LEVEL_PATTERNS.items():
                if re.search(pat, text):
                    found["study_level"] = level
                    break
            for field in FIELDS:
                if field in text:
                    found["field_of_study"] = field
                    break

        if re.search(r"\b(budget|afford|spend)\b", text):
            m = re.search(
                r"(\$|£|€|usd|gbp|eur|pkr)?\s?(\d[\d,]*(?:\.\d+)?)\s?(k)?\s?(usd|gbp|eur|pkr|"
                r"dollars|pounds|euros)?",
                text,
            )
            if m and m.group(2):
                amount = float(m.group(2).replace(",", ""))
                if m.group(3):
                    amount *= 1000
                unit = (m.group(1) or m.group(4) or "usd").strip()
                unit = {"dollars": "usd", "pounds": "gbp", "euros": "eur"}.get(unit, unit)
                found["budget_usd_per_year"] = int(amount * TO_USD.get(unit, 1.0))

        m = re.search(r"\b(" + "|".join(m[:3] for m in MONTHS) + r")[a-z]*\s+(20\d\d)\b", text)
        if m:
            month = next(full for full in MONTHS if full.startswith(m.group(1)))
            found["intake"] = f"{month.title()} {m.group(2)}"
        else:
            m = re.search(r"\b(fall|autumn|spring)\s+(20\d\d)\b", text)
            if m:
                month = "September" if m.group(1) in ("fall", "autumn") else "January"
                found["intake"] = f"{month} {m.group(2)}"

        m = re.search(r"\b(ielts|toefl|pte|duolingo)\D{0,12}(\d{1,3}(?:\.\d)?)", text)
        if m:
            found["english_test"] = f"{m.group(1).upper()} {m.group(2)}"
        elif re.search(r"(not|haven't|havent|didn't|didnt) (yet )?(taken|given|done)", text):
            found["english_test"] = "not taken"

        m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", message)
        if m:
            found["email"] = m.group(0)
        m = re.search(r"my name is ([A-Za-z]+)", message, re.IGNORECASE)
        if m:
            found["name"] = m.group(1).title()

        return StudentProfile(**found)

    def classify_intent(self, message: str, history: list[dict]) -> Intent:
        text = message.lower().strip()
        if re.search(r"\b(apply|book|contact me|call me|ready to|speak to|talk to)\b", text):
            return "apply"
        is_question = "?" in text or re.match(
            r"^(what|how|which|when|where|why|who|can|could|do|does|is|are|should|will)\b", text
        )
        if is_question:
            return "question" if DOMAIN_WORDS.search(text) else "off_topic"
        return "smalltalk"

    # -- generation ------------------------------------------------------

    def answer(
        self,
        question: str,
        chunks: list[Chunk],
        profile: StudentProfile,
        follow_up: str | None,
        history: list[dict],
    ) -> str:
        parts = []
        for i, chunk in enumerate(chunks[:2], 1):
            body = chunk.text.split("\n", 1)[-1].strip()  # drop the title line
            sentences = re.split(r"(?<=[.!?])\s+", body)
            parts.append(" ".join(sentences[:2]) + f" [{i}]")
        reply = "From our guides: " + " ".join(parts)
        if follow_up:
            reply += f"\n\n{follow_up}"
        return reply

    def direct_reply(self, message: str, intent: Intent, follow_up: str | None) -> str:
        if intent == "off_topic":
            reply = "I can only help with studying abroad: universities, visas, costs and so on."
        else:
            reply = "Thanks, noted."
        if follow_up:
            reply += f" {follow_up}"
        return reply
