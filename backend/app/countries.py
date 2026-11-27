"""Country detection shared by retrieval routing and the offline model."""

import re

COUNTRY_PATTERNS = {
    "uk": r"\b(uk|u\.k\.|united kingdom|england|scotland|wales|britain|london)\b",
    "usa": r"\b(usa|u\.s\.|united states|america|the us)\b",
    "canada": r"\bcanada\b",
    "australia": r"\baustralia\b",
    "germany": r"\bgermany\b",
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
