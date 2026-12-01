from app.countries import detect_countries
from app.evals import run


def test_country_names_and_adjectives_are_detected():
    assert detect_countries("Do I need to speak German there?") == ["germany"]
    assert detect_countries("Do American universities need the GRE?") == ["usa"]
    assert detect_countries("Australian or Canadian degree?") == ["canada", "australia"]
    assert detect_countries("a British masters") == ["uk"]
    assert detect_countries("What is the best pizza place in Lahore?") == []


def test_retrieval_eval_runs_and_holds_off_topic_questions(settings):
    report = run(settings.model_copy(update={"min_relevance": 0.25}))
    current = report["current"]
    assert current["in_scope"] == 26 and current["off_topic"] == 4
    # Offline hashing embeddings are weak, so only guard against regressions here.
    assert current["off_topic_held"] == 4
    assert current["hit_at_k"] >= 18
