from collections import OrderedDict

from app.modules.candidate.public import ProfileContent
from app.modules.cv.schemas import (
    CVContent,
    CVEducation,
    CVProject,
    CVRole,
    Person,
    SkillGroup,
    TailoredCVOutput,
)

CATEGORY_LABELS = {
    "language": "Languages",
    "framework": "Frameworks",
    "database": "Databases",
    "cloud": "Cloud",
    "tool": "Tools",
    "practice": "Practices",
    "domain": "Domains",
    "soft": "Soft skills",
    "other": "Other",
}


def person_of(profile: ProfileContent, headline: str | None = None) -> Person:
    return Person(
        full_name=profile.full_name,
        headline=headline or profile.headline,
        email=profile.email,
        phone=profile.phone,
        location=profile.location,
        links=[{"label": link.label, "url": link.url} for link in profile.links],
    )


def _role_bullets(summary: str | None, achievements: list[str]) -> list[str]:
    return [*([summary] if summary else []), *achievements]


def group_skills(profile: ProfileContent, ordered: list[str] | None = None) -> list[SkillGroup]:
    by_name = {s.name.lower(): s for s in profile.skills}
    names = ordered if ordered is not None else [s.name for s in profile.skills]
    groups: OrderedDict[str, list[str]] = OrderedDict()
    for name in names:
        skill = by_name.get(name.lower())
        if skill is None:
            continue
        label = CATEGORY_LABELS.get(skill.category.value, skill.category.value.title())
        if skill.name not in groups.setdefault(label, []):
            groups[label].append(skill.name)
    return [SkillGroup(category=k, items=v) for k, v in groups.items()]


def from_profile(profile: ProfileContent) -> CVContent:
    return CVContent(
        person=person_of(profile),
        summary=profile.summary,
        experience=[
            CVRole(
                id=e.id,
                title=e.title,
                company=e.company,
                location=e.location,
                start=e.start,
                end=None if e.current else e.end,
                bullets=_role_bullets(e.summary, e.achievements),
            )
            for e in profile.experience
        ],
        projects=[
            CVProject(id=p.id, name=p.name, description=p.description, tech=p.technologies)
            for p in profile.projects
        ],
        skills=group_skills(profile),
        education=[
            CVEducation(
                degree=" in ".join(x for x in [e.degree, e.field] if x),
                institution=e.institution,
                start=e.start,
                end=e.end,
                details=e.grade,
            )
            for e in profile.education
        ],
        certifications=[
            {"name": c.name, "issuer": c.issuer, "year": c.year} for c in profile.certifications
        ],
        languages=[{"name": lang.name, "level": lang.level} for lang in profile.languages],
    )


def apply_tailoring(profile: ProfileContent, tailored: TailoredCVOutput) -> CVContent:
    """Merge AI output onto the profile. Unknown ids and skills are dropped, never invented."""
    base = from_profile(profile)
    roles = {r.id: r for r in base.experience}
    ordered: list[CVRole] = []
    for item in tailored.experience:
        role = roles.pop(item.experience_id, None)
        if role is None:
            continue
        bullets = [b.text.strip() for b in item.bullets if b.text.strip()]
        ordered.append(role.model_copy(update={"bullets": bullets or role.bullets}))
    ordered.extend(roles.values())
    projects = {p.id: p for p in base.projects}
    chosen = [projects[i] for i in tailored.project_ids if i in projects]
    return base.model_copy(
        update={
            "person": person_of(profile, tailored.headline.strip() or None),
            "summary": tailored.summary.strip() or base.summary,
            "experience": ordered,
            "projects": chosen if tailored.project_ids else base.projects,
            "skills": group_skills(profile, tailored.skills) or base.skills,
        }
    )


def as_text(cv: CVContent) -> str:
    lines: list[str] = [cv.person.full_name, cv.person.headline or ""]
    lines += [x for x in [cv.person.email, cv.person.phone, cv.person.location] if x]
    if cv.summary:
        lines += ["Summary", cv.summary]
    if cv.experience:
        lines.append("Experience")
        for r in cv.experience:
            lines.append(f"{r.title} {r.company} {r.start or ''} {r.end or 'Present'}")
            lines += r.bullets
    if cv.projects:
        lines.append("Projects")
        for p in cv.projects:
            lines += [p.name, p.description or "", " ".join(p.tech)]
    if cv.skills:
        lines.append("Skills")
        lines += [f"{g.category}: {', '.join(g.items)}" for g in cv.skills]
    if cv.education:
        lines.append("Education")
        lines += [f"{e.degree} {e.institution} {e.start or ''} {e.end or ''}" for e in cv.education]
    if cv.certifications:
        lines.append("Certifications")
        lines += [str(c.get("name") or "") for c in cv.certifications]
    return "\n".join(x for x in lines if x)
