from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SimilarityResult:
    scores: list[float]
    method: str
    pending: int


class SimilarityPort(Protocol):
    async def similarities(self, query: str, documents: list[str]) -> SimilarityResult:
        """Scores in [0, 1]. Never computes dense vectors in-request; missing ones are queued."""
        ...

    async def queue_texts(self, texts: list[str]) -> None:
        """Ask the worker to precompute vectors (e.g. for newly fetched jobs)."""
        ...

    @property
    def enabled(self) -> bool: ...
