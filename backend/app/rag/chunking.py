"""Turn the markdown knowledge base into retrievable chunks.

Each knowledge file starts with a small front matter block:

    ---
    country: uk            # or "general"
    topic: destination
    source: https://www.gov.uk/student-visa
    ---

The file is split on "## " headings so every chunk is one self-contained topic
(for example "Post-study work"). Long sections are split again on paragraph
boundaries with a little overlap, so a fact is never cut in half.
"""

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

MAX_CHARS = 1200
OVERLAP_PARAGRAPHS = 1


@dataclass
class Chunk:
    id: str
    title: str
    text: str
    file: str
    metadata: dict = field(default_factory=dict)


def parse_front_matter(raw: str) -> tuple[dict, str]:
    match = re.match(r"^---\n(.*?)\n---\n", raw, re.DOTALL)
    if not match:
        return {}, raw
    meta = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.split("#", 1)[0].strip()
    return meta, raw[match.end() :]


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    parts: list[str] = []
    current: list[str] = []
    for para in paragraphs:
        if current and len("\n\n".join([*current, para])) > MAX_CHARS:
            parts.append("\n\n".join(current))
            current = current[-OVERLAP_PARAGRAPHS:]
        current.append(para)
    if current:
        parts.append("\n\n".join(current))
    return parts


def _stable_id(*parts: str) -> str:
    # Qdrant accepts UUID strings; a content hash keeps ids stable across re-ingests.
    digest = hashlib.sha256("|".join(parts).encode()).hexdigest()
    return f"{digest[:8]}-{digest[8:12]}-{digest[12:16]}-{digest[16:20]}-{digest[20:32]}"


def chunk_markdown(raw: str, file_name: str) -> list[Chunk]:
    meta, body = parse_front_matter(raw)
    doc_title_match = re.search(r"^# (.+)$", body, re.MULTILINE)
    doc_title = doc_title_match.group(1).strip() if doc_title_match else file_name

    sections = re.split(r"^## ", body, flags=re.MULTILINE)
    chunks: list[Chunk] = []
    for section in sections[1:]:
        heading, _, content = section.partition("\n")
        content = content.strip()
        if not content:
            continue
        title = f"{doc_title}: {heading.strip()}"
        for n, piece in enumerate(_split_long(content)):
            chunks.append(
                Chunk(
                    id=_stable_id(file_name, heading, str(n)),
                    title=title,
                    # The title goes into the embedded text so "UK: Post-study work"
                    # is found even when the paragraph never says "UK".
                    text=f"{title}\n{piece}",
                    file=file_name,
                    metadata={
                        "country": meta.get("country", "general"),
                        "topic": meta.get("topic", "general"),
                        "source": meta.get("source", ""),
                    },
                )
            )
    return chunks


def load_knowledge(directory: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(directory.glob("*.md")):
        chunks.extend(chunk_markdown(path.read_text(encoding="utf-8"), path.name))
    return chunks
