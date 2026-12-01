"""Country detection shared by retrieval routing and the offline model."""

import re

# Adjectives count too: "German universities" and "an American degree" are about the country.
COUNTRY_PATTERNS = {
    "uk": r"\b(uk|u\.k\.|united kingdom|england|scotland|wales|britain|british|london)\b",
    "usa": r"\b(usa|u\.s\.|united states|america|american|the us)\b",
    "canada": r"\b(canada|canadian)\b",
    "australia": r"\b(australia|australian)\b",
    "germany": r"\b(germany|german)\b",
}

COUNTRY_NAMES = {
    "uk": "UK",
    "usa": "USA",
    "canada": "Canada",
    "australia": "Australia",
    "germany": "Germany",
}


def detect_countries(text: str) -> list[str]:
    lowered = text.lower()
    return [country for country, pattern in COUNTRY_PATTERNS.items() if re.search(pattern, lowered)]
