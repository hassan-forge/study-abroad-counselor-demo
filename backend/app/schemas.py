"""Data shapes shared by the agents, the API and the lead store."""

from typing import Literal

from pydantic import BaseModel, Field

Country = Literal["uk", "usa", "canada", "australia", "germany"]
StudyLevel = Literal["foundation", "bachelors", "masters", "phd"]
Intent = Literal["question", "apply", "smalltalk", "off_topic"]
LeadStatus = Literal["cold", "warm", "hot"]


class StudentProfile(BaseModel):
    """What the counselor has learned about the student so far.

    Every field is optional because students reveal details over several
    messages. New values from the latest message overwrite old ones; a missing
    value never erases something we already know.
    """

    name: str | None = None
    email: str | None = None
    destinations: list[Country] = Field(default_factory=list)
    study_level: StudyLevel | None = None
    field_of_study: str | None = None
    budget_usd_per_year: int | None = None
    intake: str | None = Field(default=None, description="Target start, e.g. 'September 2027'")
    english_test: str | None = Field(default=None, description="e.g. 'IELTS 6.5' or 'not taken'")

    def merge(self, update: "StudentProfile") -> "StudentProfile":
        data = self.model_dump()
        for key, value in update.model_dump().items():
            if value not in (None, [], ""):
                data[key] = value
        return StudentProfile(**data)


class Source(BaseModel):
    id: int
    title: str
    file: str
    score: float


class LeadAssessment(BaseModel):
    score: int
    status: LeadStatus
    reasons: list[str]
    missing: list[str]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    intent: Intent
    sources: list[Source]
    profile: StudentProfile
    lead: LeadAssessment
    handed_off: bool
    steps: list[str]
