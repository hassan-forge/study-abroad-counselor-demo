"""Rule-based lead qualification.

This step deliberately does not use the LLM. The sales team needs to know
exactly why a lead was marked hot, the rules need to be tuned by the business
without prompt changes, and the same profile must always get the same score.

The budget floors below are example thresholds a consultancy might set for a
realistic yearly total (tuition plus living). They are business rules for this
demo, not official figures.
"""

from datetime import date

from app.countries import COUNTRY_NAMES
from app.schemas import LeadAssessment, StudentProfile

MIN_YEARLY_BUDGET_USD = {
    "uk": 30_000,
    "usa": 40_000,
    "canada": 30_000,
    "australia": 35_000,
    "germany": 14_000,
}
MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]

# Order matters: this is also the order the counselor asks for missing details.
FOLLOW_UP_QUESTIONS = {
    "destinations": "Which country are you most interested in studying in?",
    "study_level": "Are you looking at a bachelor's, a master's or a PhD?",
    "field_of_study": "What subject would you like to study?",
    "budget_usd_per_year": "Roughly what yearly budget do you have for tuition and living costs?",
    "intake": "When would you like to start, for example September 2027?",
    "english_test": "Have you taken an English test such as IELTS, TOEFL or PTE yet?",
    "email": "If you'd like a counselor to follow up, what's the best email to reach you?",
}


def _month_number(word: str) -> int | None:
    """Full month names and common short forms: "sep", "sept", "jan."."""
    word = word.rstrip(".")
    if word == "sept":
        word = "sep"
    for number, name in enumerate(MONTHS, start=1):
        if word == name or (len(word) >= 3 and name.startswith(word)):
            return number
    return None


def months_until(intake: str, today: date) -> int | None:
    parts = intake.lower().replace(",", " ").split()
    if len(parts) != 2:
        return None
    # Students write both "September 2027" and "2027 September".
    if parts[0].isdigit():
        parts.reverse()
    month = _month_number(parts[0])
    if month is None or not parts[1].isdigit() or len(parts[1]) != 4:
        return None
    year = int(parts[1])
    return (year - today.year) * 12 + (month - today.month)


def missing_fields(profile: StudentProfile) -> list[str]:
    data = profile.model_dump()
    return [name for name in FOLLOW_UP_QUESTIONS if data.get(name) in (None, [], "")]


def next_question(profile: StudentProfile) -> str | None:
    missing = missing_fields(profile)
    return FOLLOW_UP_QUESTIONS[missing[0]] if missing else None


def assess(
    profile: StudentProfile,
    wants_to_apply: bool = False,
    hot_threshold: int = 70,
    today: date | None = None,
) -> LeadAssessment:
    today = today or date.today()
    score = 0
    reasons: list[str] = []

    if profile.destinations:
        score += 20
        names = ", ".join(COUNTRY_NAMES[c] for c in profile.destinations)
        reasons.append(f"Destination chosen: {names}")
    if profile.study_level:
        score += 15
        reasons.append(f"Study level known: {profile.study_level}")
    if profile.field_of_study:
        score += 10
        reasons.append(f"Subject known: {profile.field_of_study}")

    if profile.budget_usd_per_year is not None:
        score += 10
        floors = [MIN_YEARLY_BUDGET_USD[c] for c in profile.destinations]
        if floors and profile.budget_usd_per_year >= min(floors):
            score += 10
            reasons.append("Budget fits at least one chosen destination")
        elif floors:
            reasons.append("Budget is below the usual range for the chosen destinations")

    if profile.intake:
        months = months_until(profile.intake, today)
        if months is not None and 0 <= months <= 12:
            score += 15
            reasons.append(f"Starting within a year ({profile.intake})")
        elif months is not None and months > 12:
            score += 5
            reasons.append(f"Starting later ({profile.intake})")

    if profile.english_test and profile.english_test != "not taken":
        score += 10
        reasons.append(f"English test done: {profile.english_test}")

    if profile.email:
        score += 5
        reasons.append("Contact details shared")
    if wants_to_apply:
        score += 10
        reasons.append("Asked to apply or speak to a counselor")

    score = min(score, 100)
    if score >= hot_threshold:
        status = "hot"
    elif score >= 40:
        status = "warm"
    else:
        status = "cold"
    return LeadAssessment(
        score=score, status=status, reasons=reasons, missing=missing_fields(profile)
    )
