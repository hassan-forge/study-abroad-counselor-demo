from datetime import date

from app.leads.scoring import assess, months_until, next_question
from app.schemas import StudentProfile

TODAY = date(2026, 11, 27)


def test_empty_profile_is_cold_and_asks_for_destination_first():
    lead = assess(StudentProfile(), today=TODAY)
    assert lead.status == "cold"
    assert lead.score == 0
    assert next_question(StudentProfile()).startswith("Which country")


def test_complete_profile_is_hot():
    profile = StudentProfile(
        email="ali@example.com",
        destinations=["uk"],
        study_level="masters",
        field_of_study="computer science",
        budget_usd_per_year=40_000,
        intake="September 2027",
        english_test="IELTS 7",
    )
    lead = assess(profile, today=TODAY)
    assert lead.status == "hot"
    assert lead.score == 95
    assert lead.missing == []
    assert next_question(profile) is None


def test_budget_below_destination_floor_is_flagged_not_rewarded():
    low = StudentProfile(destinations=["usa"], budget_usd_per_year=10_000)
    ok = StudentProfile(destinations=["usa"], budget_usd_per_year=50_000)
    assert assess(ok, today=TODAY).score - assess(low, today=TODAY).score == 10
    assert any("below" in r for r in assess(low, today=TODAY).reasons)


def test_far_intake_scores_less_than_near_intake():
    near = assess(StudentProfile(intake="September 2027"), today=TODAY)
    far = assess(StudentProfile(intake="September 2029"), today=TODAY)
    assert near.score > far.score


def test_months_until():
    assert months_until("September 2027", TODAY) == 10
    assert months_until("sometime soon", TODAY) is None


def test_months_until_accepts_short_month_names_and_either_order():
    assert months_until("Sep 2027", TODAY) == 10
    assert months_until("Sept. 2027", TODAY) == 10
    assert months_until("2027 September", TODAY) == 10
    assert months_until("Jan, 2028", TODAY) == 14


def test_months_until_rejects_ambiguous_input():
    assert months_until("ma 2027", TODAY) is None  # too short to tell March from May
    assert months_until("September 27", TODAY) is None
    assert months_until("September", TODAY) is None


def test_wanting_to_apply_adds_points():
    base = StudentProfile(destinations=["canada"])
    assert assess(base, wants_to_apply=True, today=TODAY).score == 30
