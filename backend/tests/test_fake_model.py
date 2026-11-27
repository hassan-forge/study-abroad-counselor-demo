from app.llm.fake_provider import FakeModel

model = FakeModel()


def test_extracts_profile_details_from_a_sentence():
    profile = model.extract_profile(
        "Hi, my name is Sara. I want to do a masters in data science in the UK. "
        "My budget is £30k and I'm aiming for fall 2027. IELTS 7.5. sara@example.com",
        [],
    )
    assert profile.name == "Sara"
    assert profile.destinations == ["uk"]
    assert profile.study_level == "masters"
    assert profile.field_of_study == "data science"
    assert profile.budget_usd_per_year == 38_100
    assert profile.intake == "September 2027"
    assert profile.english_test == "IELTS 7.5"
    assert profile.email == "sara@example.com"


def test_does_not_treat_a_question_about_a_country_as_a_choice():
    assert model.extract_profile("What is the visa process for Canada?", []).destinations == []


def test_intent_classification():
    assert model.classify_intent("How do I get a UK student visa?", []) == "question"
    assert model.classify_intent("I'm ready to apply, please contact me", []) == "apply"
    assert model.classify_intent("Thanks!", []) == "smalltalk"
    assert model.classify_intent("Who won the cricket match?", []) == "off_topic"


def test_embeddings_are_normalised_and_deterministic():
    a, b = model.embed(["student visa uk", "student visa uk"])
    assert a == b
    assert abs(sum(x * x for x in a) - 1) < 1e-9
