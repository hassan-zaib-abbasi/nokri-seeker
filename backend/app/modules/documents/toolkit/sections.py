import re
from collections.abc import Iterable

from app.modules.documents.toolkit.models import Line, Section

MAX_HEADING_WORDS = 5
MAX_HEADING_CHARS = 40


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z ]", "", text.lower()).strip()


def is_heading(line: Line, known_headings: frozenset[str]) -> bool:
    text = line.text.strip()
    if not text or len(text) > MAX_HEADING_CHARS * 2:
        return False
    if _normalize(text) in known_headings:
        return True
    short = len(text.split()) <= MAX_HEADING_WORDS and len(text) <= MAX_HEADING_CHARS
    letters = [c for c in text if c.isalpha()]
    shouting = bool(letters) and all(c.isupper() for c in letters)
    return short and (line.heading_hint or shouting)


def detect_sections(lines: Iterable[Line], known_headings: frozenset[str]) -> list[Section]:
    sections: list[Section] = []
    heading: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        content = "\n".join(buffer).strip()
        if heading is not None or content:
            sections.append(Section(heading=heading, content=content))

    for line in lines:
        if is_heading(line, known_headings):
            flush()
            heading, buffer = line.text.strip().rstrip(":"), []
        elif any(c.isalnum() for c in line.text):
            buffer.append(line.text.rstrip())
    flush()
    return sections
