from app.config import get_settings
from app.rag.chunking import MAX_CHARS, chunk_markdown, load_knowledge, parse_front_matter

DOC = """---
country: uk   # a comment
topic: destination
source: https://example.org
---
# Studying in the UK

## Student visa
You need a CAS.

## Empty section

## Work
Up to 20 hours.
"""


def test_front_matter_is_parsed_and_comments_dropped():
    meta, body = parse_front_matter(DOC)
    assert meta == {"country": "uk", "topic": "destination", "source": "https://example.org"}
    assert body.startswith("# Studying in the UK")


def test_one_chunk_per_section_with_document_title():
    chunks = chunk_markdown(DOC, "uk.md")
    assert [c.title for c in chunks] == [
        "Studying in the UK: Student visa",
        "Studying in the UK: Work",
    ]
    assert chunks[0].text.startswith("Studying in the UK: Student visa\n")
    assert chunks[0].metadata["country"] == "uk"


def test_ids_are_stable_across_runs():
    assert [c.id for c in chunk_markdown(DOC, "uk.md")] == [
        c.id for c in chunk_markdown(DOC, "uk.md")
    ]


def test_long_sections_are_split_with_overlap():
    paragraphs = "\n\n".join(f"Paragraph {i}. " + "word " * 60 for i in range(12))
    chunks = chunk_markdown(f"# T\n\n## Long\n{paragraphs}\n", "t.md")
    assert len(chunks) > 1
    assert all(len(c.text) <= MAX_CHARS + 200 for c in chunks)
    last_para_of_first = chunks[0].text.split("\n\n")[-1]
    assert last_para_of_first in chunks[1].text


def test_bundled_knowledge_base_loads():
    chunks = load_knowledge(get_settings().knowledge_dir)
    countries = {c.metadata["country"] for c in chunks}
    assert {"uk", "usa", "canada", "australia", "germany", "general"} <= countries
    assert len(chunks) > 40
