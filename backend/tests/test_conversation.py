from app.agents.nodes import NO_ANSWER
from app.counselor import Counselor
from tests.conftest import TODAY


def test_full_conversation_qualifies_and_hands_off_once(counselor):
    sid = "student-1"

    r1 = counselor.chat("Hi, I want to do a masters in computer science in the UK", sid)
    assert r1.profile.destinations == ["uk"]
    assert r1.profile.study_level == "masters"
    assert "budget" in r1.reply.lower()  # asks for the next missing detail
    assert r1.lead.status == "warm"  # destination, level and subject known
    assert not r1.handed_off

    r2 = counselor.chat("How long can I work after I graduate?", sid)
    assert r2.intent == "question"
    assert r2.sources
    assert all(
        s.file
        in {
            "uk.md",
            "documents.md",
            "english-tests.md",
            "scholarships.md",
            "consultancy-process.md",
        }
        for s in r2.sources
    )
    assert r2.profile.study_level == "masters"  # remembered from turn one

    r3 = counselor.chat(
        "My budget is $40k, I want to start September 2027 and I have IELTS 7. "
        "Email me at ali@example.com",
        sid,
    )
    assert r3.lead.status == "hot"
    assert r3.handed_off
    assert "ali@example.com" in r3.reply
    assert "handoff" in r3.steps

    leads = counselor.leads.list()
    assert len(leads) == 1
    assert leads[0]["session_id"] == sid
    assert leads[0]["profile"]["field_of_study"] == "computer science"

    r4 = counselor.chat("Thanks!", sid)
    assert r4.handed_off
    assert "handoff" not in r4.steps  # never hands off the same student twice


def test_sessions_are_isolated(counselor):
    counselor.chat("I want to study a bachelors in Canada", "a")
    other = counselor.chat("Hello", "b")
    assert other.profile.destinations == []


def test_off_topic_skips_retrieval(counselor):
    r = counselor.chat("Who won the cricket match yesterday?", "c")
    assert r.intent == "off_topic"
    assert r.sources == []
    assert "retrieve" not in r.steps


def test_parallel_understanding_steps_both_run(counselor):
    r = counselor.chat("What scholarships exist for a masters in Germany?", "d")
    assert {"extract_profile", "classify_intent", "retrieve", "answer", "qualify"} <= set(r.steps)


def test_refuses_to_guess_when_nothing_relevant_is_found(settings):
    strict = Counselor(settings.model_copy(update={"min_relevance": 0.99}), today=TODAY)
    r = strict.chat("How do I get a student visa?", "e")
    assert r.reply.startswith(NO_ANSWER)
    assert r.sources == []


def test_ready_student_without_email_is_asked_for_it(counselor):
    r = counselor.chat("I'm ready to apply for a masters in the UK", "f")
    assert "email" in r.reply.lower()
    assert not r.handed_off
