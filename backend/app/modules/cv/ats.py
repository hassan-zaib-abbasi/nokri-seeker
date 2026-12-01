import re
from dataclasses import dataclass
from typing import Any

from app.modules.cv.schemas import ATSCheck, ATSReport

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
YEAR = re.compile(r"\b(19|20)\d{2}\b")
BULLET_MARKS = "".join(map(chr, (0x2022, 0x25AA, 0x25CF, 0x2013)))
BULLET = re.compile(rf"^\s*(?:[-*{BULLET_MARKS}]|\d+[.)])\s+(.+)$", re.MULTILINE)
DIGIT = re.compile(r"\d")
SECTION_WORDS = {
    "summary": ["summary", "profile", "about", "objective"],
    "experience": ["experience", "employment", "work history"],
    "skills": ["skills", "technologies", "tech stack", "competencies"],
    "education": ["education", "qualifications", "degree"],
}


@dataclass(frozen=True)
class ATSInput:
    text: str
    found_skills: list[str]
    bullets: list[str] | None
    pages: int | None
    must_have: list[str]
    nice_to_have: list[str]
    roles: int
    source: str


def _contains(text: str, keyword: str, found: set[str]) -> bool:
    if keyword.lower() in found:
        return True
    return re.search(rf"(?<![\w+#]){re.escape(keyword.lower())}(?![\w+#])", text) is not None


def evaluate(data: ATSInput, settings: dict[str, Any]) -> ATSReport:
    weights: dict[str, float] = settings["ats.weights"]
    low, high = settings["ats.word_range"]
    lower = data.text.lower()
    found = {s.lower() for s in data.found_skills}
    must_weight = float(settings["matching.must_have_weight"])
    keywords = [(k, must_weight) for k in data.must_have] + [
        (k, 1.0) for k in data.nice_to_have if k not in data.must_have
    ]
    matched = [k for k, _ in keywords if _contains(lower, k, found)]
    missing = [k for k, _ in keywords if k not in matched]
    total = sum(w for _, w in keywords)
    keyword_score = sum(w for k, w in keywords if k in matched) / total if total else 1.0

    present = [name for name, words in SECTION_WORDS.items() if any(w in lower for w in words)]
    words = len(data.text.split())
    length_score = (
        1.0
        if low <= words <= high
        else max(0.0, 1 - abs(words - (low if words < low else high)) / low)
    )
    has_email, has_phone = bool(EMAIL.search(data.text)), bool(PHONE.search(data.text))
    bullets = (
        data.bullets
        if data.bullets is not None
        else [m.group(1) for m in BULLET.finditer(data.text)]
    )
    quantified = sum(1 for b in bullets if DIGIT.search(b)) / len(bullets) if bullets else 0.0
    target_ratio = float(settings["ats.quantified_ratio"])
    years = len(YEAR.findall(data.text))
    date_score = min(1.0, years / max(1, data.roles)) if data.roles else (1.0 if years else 0.0)

    checks = [
        ATSCheck(
            key="keywords",
            passed=keyword_score >= 0.6,
            score=keyword_score,
            weight=weights["keywords"],
            detail=f"{len(matched)} of {len(keywords)} job keywords found",
        ),
        ATSCheck(
            key="sections",
            passed=len(present) == len(SECTION_WORDS),
            score=len(present) / len(SECTION_WORDS),
            weight=weights["sections"],
            detail=", ".join(present) or "none",
        ),
        ATSCheck(
            key="contact",
            passed=has_email and has_phone,
            score=(has_email + has_phone) / 2,
            weight=weights["contact"],
            detail=f"email {'yes' if has_email else 'no'}, phone {'yes' if has_phone else 'no'}",
        ),
        ATSCheck(
            key="length",
            passed=low <= words <= high,
            score=length_score,
            weight=weights["length"],
            detail=f"{words} words (aim for {low}-{high})",
        ),
        ATSCheck(
            key="quantified",
            passed=quantified >= target_ratio,
            score=min(1.0, quantified / target_ratio) if target_ratio else 1.0,
            weight=weights["quantified"],
            detail=f"{round(quantified * 100)}% of {len(bullets)} bullets include numbers",
        ),
        ATSCheck(
            key="dates",
            passed=date_score >= 1.0,
            score=date_score,
            weight=weights["dates"],
            detail=f"{years} dates found for {data.roles} roles",
        ),
    ]
    if data.pages is not None:
        max_pages = int(settings["ats.max_pages"])
        checks.append(
            ATSCheck(
                key="pages",
                passed=data.pages <= max_pages,
                score=1.0 if data.pages <= max_pages else 0.5,
                weight=weights["pages"],
                detail=f"{data.pages} pages (max {max_pages})",
            )
        )
    weight_sum = sum(c.weight for c in checks) or 1.0
    score = round(100 * sum(c.score * c.weight for c in checks) / weight_sum)
    return ATSReport(
        score=score,
        checks=checks,
        matched_keywords=matched,
        missing_keywords=missing,
        word_count=words,
        source=data.source,
    )
