import json
import re
from pathlib import Path

from pydantic import BaseModel, TypeAdapter

from app.modules.candidate.profile_schema import SkillCategory
from app.modules.candidate.repository import SkillsRepository

TAXONOMY_SEED_FILE = "skills_taxonomy.json"


class TaxonomyEntry(BaseModel):
    name: str
    category: SkillCategory
    aliases: list[str] = []
    ambiguous: list[str] = []


def _key(name: str) -> str:
    return re.sub(r"[\s_\-]+", " ", name.strip().lower()).replace(" .", ".")


class SkillsService:
    """Maps aliases ("JS", "Postgres", "k8s") to canonical names so matching compares like."""

    def __init__(self, repository: SkillsRepository, seed_dir: Path) -> None:
        self._repository = repository
        self._seed_dir = seed_dir
        self._index: dict[str, tuple[str, SkillCategory]] = {}
        self._pattern: re.Pattern[str] | None = None

    async def load(self) -> None:
        seed = self._seed_dir / TAXONOMY_SEED_FILE
        if seed.exists():
            for entry in TypeAdapter(list[TaxonomyEntry]).validate_python(
                json.loads(seed.read_text("utf-8"))
            ):
                await self._repository.insert_if_missing(entry.model_dump(mode="json"))
        index: dict[str, tuple[str, SkillCategory]] = {}
        text_aliases: set[str] = set()
        for doc in await self._repository.all():
            entry = TaxonomyEntry.model_validate(doc)
            skip = {_key(a) for a in entry.ambiguous}
            for alias in [entry.name, *entry.aliases]:
                index[_key(alias)] = (entry.name, entry.category)
                if _key(alias) not in skip and len(_key(alias)) > 1:
                    text_aliases.add(_key(alias))
        self._index = index
        aliases = sorted(text_aliases, key=len, reverse=True)
        self._pattern = (
            re.compile(
                r"(?<![a-z0-9])(" + "|".join(re.escape(a) for a in aliases) + r")(?![a-z0-9])"
            )
            if aliases
            else None
        )

    def normalize(self, name: str) -> tuple[str, SkillCategory | None]:
        hit = self._index.get(_key(name))
        return hit if hit else (name.strip(), None)

    def normalize_many(self, names: list[str]) -> list[str]:
        seen: dict[str, str] = {}
        for raw in names:
            canonical, _ = self.normalize(raw)
            seen.setdefault(canonical.lower(), canonical)
        return list(seen.values())

    def find_in_text(self, text: str) -> list[str]:
        """Canonical skills mentioned in free text (job descriptions), in first-seen order."""
        if self._pattern is None:
            return []
        found: dict[str, None] = {}
        for match in self._pattern.finditer(_key(text)):
            found.setdefault(self._index[match.group(1)][0], None)
        return list(found)

    def entries(self) -> int:
        return len(self._index)
