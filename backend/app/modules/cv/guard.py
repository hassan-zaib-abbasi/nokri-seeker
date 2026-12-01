import re
from collections.abc import Iterable, Sequence

from app.modules.candidate.public import ProfileContent
from app.modules.cv.schemas import (
    CoverLetterOutput,
    GroundingIssue,
    IssueSeverity,
    TailoredCVOutput,
)

NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?(?:\s?[%xkKmM+])?")


def _numbers(text: str) -> set[str]:
    return {re.sub(r"[\s,]", "", m.group(0)).rstrip("+").lower() for m in NUMBER.finditer(text)}


def source_texts(profile: ProfileContent) -> dict[str, str]:
    """Every citable fact in the profile, keyed by the id the AI is asked to cite."""
    texts: dict[str, str] = {}
    if profile.summary:
        texts["summary"] = profile.summary
    for e in profile.experience:
        texts[e.id] = " ".join(
            [
                e.title,
                e.company,
                e.location or "",
                e.start or "",
                e.end or "",
                e.summary or "",
                *e.achievements,
                *e.technologies,
            ]
        )
    for p in profile.projects:
        texts[p.id] = " ".join(
            [p.name, p.description or "", p.role or "", *p.technologies, *p.highlights]
        )
    for ed in profile.education:
        texts[ed.id] = " ".join([ed.degree, ed.field or "", ed.institution, ed.grade or ""])
    for c in profile.certifications:
        texts[c.id] = " ".join([c.name, c.issuer or "", c.year or ""])
    for index, achievement in enumerate(profile.achievements):
        texts[f"achievement-{index + 1}"] = achievement
    return texts


def facts_with_notes(profile: ProfileContent, notes: Sequence[str]) -> dict[str, str]:
    """Profile facts plus statements the candidate confirmed as true, citable as 'note-N'."""
    facts = source_texts(profile)
    for index, note in enumerate(notes):
        facts[f"note-{index + 1}"] = note
    return facts


def _check_claim(
    text: str, sources: list[str], facts: dict[str, str], where: str, profile_numbers: set[str]
) -> list[GroundingIssue]:
    issues: list[GroundingIssue] = []
    unknown = [s for s in sources if s not in facts]
    if unknown:
        issues.append(
            GroundingIssue(
                severity=IssueSeverity.WARNING,
                code="unknown_source",
                message=f"Cites ids not in your profile: {', '.join(unknown)}",
                text=text,
                where=where,
            )
        )
    cited = " ".join(facts[s] for s in sources if s in facts)
    if not cited.strip():
        issues.append(
            GroundingIssue(
                severity=IssueSeverity.WARNING,
                code="no_source",
                message="Not linked to anything in your profile; check it is true",
                text=text,
                where=where,
            )
        )
    allowed = _numbers(cited) if cited.strip() else profile_numbers
    invented = sorted(n for n in _numbers(text) if n not in allowed)
    if invented:
        issues.append(
            GroundingIssue(
                severity=IssueSeverity.ERROR,
                code="unsupported_number",
                message=f"Numbers not found in the cited profile entries: {', '.join(invented)}",
                text=text,
                where=where,
            )
        )
    return issues


def _all_numbers(facts: Iterable[str]) -> set[str]:
    found: set[str] = set()
    for text in facts:
        found |= _numbers(text)
    return found


def check_cv(
    profile: ProfileContent, tailored: TailoredCVOutput, notes: Sequence[str] = ()
) -> list[GroundingIssue]:
    facts = facts_with_notes(profile, notes)
    numbers = _all_numbers(facts.values())
    issues = _check_claim(tailored.summary, tailored.summary_sources, facts, "summary", numbers)
    role_ids = {e.id for e in profile.experience}
    for role in tailored.experience:
        if role.experience_id not in role_ids:
            issues.append(
                GroundingIssue(
                    severity=IssueSeverity.ERROR,
                    code="unknown_role",
                    message="A role that is not in your profile was removed",
                    where=role.experience_id,
                )
            )
            continue
        for bullet in role.bullets:
            sources = bullet.sources or [role.experience_id]
            issues += _check_claim(bullet.text, sources, facts, role.experience_id, numbers)
    known_skills = {s.name.lower() for s in profile.skills}
    extra = [s for s in tailored.skills if s.lower() not in known_skills]
    if extra:
        issues.append(
            GroundingIssue(
                severity=IssueSeverity.ERROR,
                code="unknown_skill",
                message=f"Skills not in your profile were removed: {', '.join(extra)}",
                where="skills",
            )
        )
    project_ids = {p.id for p in profile.projects}
    missing_projects = [p for p in tailored.project_ids if p not in project_ids]
    if missing_projects:
        issues.append(
            GroundingIssue(
                severity=IssueSeverity.ERROR,
                code="unknown_project",
                message="Projects that are not in your profile were removed",
                where="projects",
            )
        )
    return issues


def check_cover_letter(
    profile: ProfileContent, letter: CoverLetterOutput, notes: Sequence[str] = ()
) -> list[GroundingIssue]:
    facts = facts_with_notes(profile, notes)
    numbers = _all_numbers(facts.values())
    issues: list[GroundingIssue] = []
    for index, paragraph in enumerate(letter.paragraphs):
        issues += [
            i
            for i in _check_claim(
                paragraph.text, paragraph.sources, facts, f"paragraph-{index + 1}", numbers
            )
            if i.code != "no_source"
        ]
    return issues


def check_edited_text(
    profile: ProfileContent, texts: dict[str, str], notes: Sequence[str] = ()
) -> list[GroundingIssue]:
    """Re-check user edits: numbers must still appear somewhere in the profile or notes."""
    numbers = _all_numbers(facts_with_notes(profile, notes).values())
    issues: list[GroundingIssue] = []
    for where, text in texts.items():
        invented = sorted(n for n in _numbers(text) if n not in numbers)
        if invented:
            issues.append(
                GroundingIssue(
                    severity=IssueSeverity.WARNING,
                    code="unsupported_number",
                    message=f"Numbers not found in your profile: {', '.join(invented)}",
                    text=text,
                    where=where,
                )
            )
    return issues
