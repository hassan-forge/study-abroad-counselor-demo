"""The agents in the counselor graph. Each node does one job and returns only
the state keys it owns."""

from dataclasses import asdict
from datetime import date

from app.agents.state import CounselorState
from app.config import Settings
from app.countries import detect_countries
from app.leads.scoring import FOLLOW_UP_QUESTIONS, assess, next_question
from app.leads.store import LeadStore
from app.llm.base import CounselorModel
from app.rag.store import Hit, KnowledgeStore
from app.schemas import LeadAssessment, StudentProfile

NO_ANSWER = (
    "I don't have verified information on that in our guides, so I won't guess. "
    "I've noted the question and a counselor will confirm it for you."
)


def _latest(state: CounselorState) -> str:
    return state["messages"][-1]["content"]


def _history(state: CounselorState) -> list[dict]:
    return state["messages"][:-1]


def _profile(state: CounselorState) -> StudentProfile:
    return StudentProfile(**(state.get("profile") or {}))


class CounselorAgents:
    def __init__(
        self,
        model: CounselorModel,
        knowledge: KnowledgeStore,
        leads: LeadStore,
        settings: Settings,
        today: date | None = None,
    ):
        self.model = model
        self.knowledge = knowledge
        self.leads = leads
        self.settings = settings
        self.today = today

    # -- understanding (these two run in parallel) -------------------------

    def extract_profile(self, state: CounselorState) -> dict:
        update = self.model.extract_profile(_latest(state), _history(state))
        return {"profile": _profile(state).merge(update).model_dump()}

    def classify_intent(self, state: CounselorState) -> dict:
        intent = self.model.classify_intent(_latest(state), _history(state))
        return {
            "intent": intent,
            # Once a student asks to apply, it stays true for the session.
            "wants_to_apply": state.get("wants_to_apply", False) or intent == "apply",
        }

    @staticmethod
    def route(state: CounselorState) -> str:
        return "retrieve" if state["intent"] in ("question", "apply") else "direct_reply"

    # -- answering -------------------------------------------------------

    def _follow_up(self, profile: StudentProfile, state: CounselorState) -> str | None:
        if state.get("handed_off"):
            return None
        lead = assess(
            profile,
            state.get("wants_to_apply", False),
            self.settings.hot_lead_threshold,
            self.today,
        )
        # A ready student without contact details: ask for the email first.
        if not profile.email and (lead.status == "hot" or state.get("wants_to_apply")):
            return FOLLOW_UP_QUESTIONS["email"]
        return next_question(profile)

    def retrieve(self, state: CounselorState) -> dict:
        question = _latest(state)
        profile = _profile(state)
        # A country named in the question wins over the saved destinations, so
        # "what about Germany?" still works for a student who picked the UK.
        countries = detect_countries(question) or list(profile.destinations)
        hits = self.knowledge.search(question, countries or None, self.settings.top_k)
        relevant = [asdict(h) for h in hits if h.score >= self.settings.min_relevance]
        return {"hits": relevant}

    def answer(self, state: CounselorState) -> dict:
        profile = _profile(state)
        follow_up = self._follow_up(profile, state)
        hits = state.get("hits") or []
        if not hits:
            reply = NO_ANSWER + (f"\n\n{follow_up}" if follow_up else "")
            return {"reply": reply}
        chunks = [Hit(**h) for h in hits]
        reply = self.model.answer(_latest(state), chunks, profile, follow_up, _history(state))
        return {"reply": reply}

    def direct_reply(self, state: CounselorState) -> dict:
        profile = _profile(state)
        follow_up = self._follow_up(profile, state)
        reply = self.model.direct_reply(_latest(state), state["intent"], follow_up)
        return {"reply": reply, "hits": []}

    # -- lead handling ---------------------------------------------------

    def qualify(self, state: CounselorState) -> dict:
        lead = assess(
            _profile(state),
            state.get("wants_to_apply", False),
            self.settings.hot_lead_threshold,
            self.today,
        )
        return {"lead": lead.model_dump()}

    @staticmethod
    def should_hand_off(state: CounselorState) -> str:
        ready = state["lead"]["status"] == "hot" and state.get("profile", {}).get("email")
        return "handoff" if ready and not state.get("handed_off") else "finish"

    def handoff(self, state: CounselorState) -> dict:
        profile = _profile(state)
        self.leads.save(state["session_id"], profile, LeadAssessment(**state["lead"]))
        note = (
            f"\n\nI've passed your details to our counseling team. "
            f"A counselor will email you at {profile.email}."
        )
        return {"handed_off": True, "reply": state["reply"] + note}

    @staticmethod
    def finish(state: CounselorState) -> dict:
        return {"messages": [{"role": "assistant", "content": state["reply"]}]}
