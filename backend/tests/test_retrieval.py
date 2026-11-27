def test_country_filter_keeps_results_on_the_right_country(counselor):
    hits = counselor.knowledge.search("post-study work after graduating", ["germany"], 5)
    assert hits
    assert {h.country for h in hits} <= {"germany", "general"}
    assert hits[0].country == "germany"


def test_unfiltered_search_finds_the_relevant_section(counselor):
    hits = counselor.knowledge.search("blocked account Sperrkonto", None, 3)
    assert "Germany" in hits[0].title


def test_reingest_does_not_duplicate_chunks(counselor, settings):
    before = counselor.knowledge.client.count(counselor.knowledge.collection).count
    counselor.knowledge.ingest_directory(settings)
    after = counselor.knowledge.client.count(counselor.knowledge.collection).count
    assert before == after
