import hashlib
import time

import anyio
import numpy as np

from app.core.logging import get_logger
from app.modules.embeddings.providers import EmbeddingProvider
from app.modules.embeddings.public import SimilarityResult
from app.modules.embeddings.repository import EmbeddingsRepository
from app.modules.embeddings.tfidf import tfidf_similarities

logger = get_logger(__name__)
STATE_CACHE_SECONDS = 30


def _cosine(a: list[float], b: list[float]) -> float:
    va, vb = np.asarray(a), np.asarray(b)
    denominator = float(np.linalg.norm(va) * np.linalg.norm(vb)) or 1.0
    return float(np.dot(va, vb) / denominator)


class EmbeddingService:
    def __init__(
        self,
        provider: EmbeddingProvider,
        repository: EmbeddingsRepository,
        max_chars: int,
        max_per_run: int,
        slow_ms_per_text: float,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._max_chars = max_chars
        self._max_per_run = max_per_run
        self._slow_ms = slow_ms_per_text
        self._degraded_cache: tuple[float, bool] = (0.0, False)

    @property
    def enabled(self) -> bool:
        return self._provider.model_id != "none"

    def _key(self, text: str) -> str:
        return hashlib.sha256(f"{self._provider.model_id}|{text}".encode()).hexdigest()

    def _clip(self, text: str) -> str:
        return text[: self._max_chars]

    async def _degraded(self) -> bool:
        checked_at, degraded = self._degraded_cache
        if time.monotonic() - checked_at > STATE_CACHE_SECONDS:
            degraded = bool((await self._repository.get_state()).get("degraded"))
            self._degraded_cache = (time.monotonic(), degraded)
        return degraded

    async def similarities(self, query: str, documents: list[str]) -> SimilarityResult:
        if not documents:
            return SimilarityResult([], "none", 0)
        if not self.enabled:
            return SimilarityResult([0.0] * len(documents), "none", 0)
        texts = [self._clip(query), *(self._clip(d) for d in documents)]
        if self._provider.dense and not await self._degraded():
            keys = [self._key(t) for t in texts]
            cached = await self._repository.get_many(keys)
            missing = [(k, t) for k, t in zip(keys, texts, strict=True) if k not in cached]
            if not missing:
                query_vector = cached[keys[0]]
                scores = [max(0.0, _cosine(query_vector, cached[k])) for k in keys[1:]]
                return SimilarityResult(scores, "dense", 0)
            await self._repository.enqueue(missing, self._provider.model_id)
            pending = len(missing)
        else:
            pending = 0
        return SimilarityResult(tfidf_similarities(texts[0], texts[1:]), "tfidf", pending)

    async def queue_texts(self, texts: list[str]) -> None:
        if self._provider.dense and self.enabled:
            items = [(self._key(self._clip(t)), self._clip(t)) for t in texts]
            cached = await self._repository.get_many([k for k, _ in items])
            await self._repository.enqueue(
                [(k, t) for k, t in items if k not in cached], self._provider.model_id
            )

    async def process_queue(self) -> int:
        """Worker-only: embeds queued texts within the per-run cap; flags slowness."""
        if not (self._provider.dense and self.enabled):
            return 0
        batch = await self._repository.next_batch(self._provider.model_id, self._max_per_run)
        if not batch:
            self._provider.unload_if_idle()
            return 0
        started = time.perf_counter()
        try:
            vectors = await anyio.to_thread.run_sync(
                self._provider.embed, [d["text"] for d in batch]
            )
        except Exception as exc:
            logger.exception("embedding_failed")
            await self._repository.set_state(True, f"{type(exc).__name__}: {exc}", None)
            return 0
        ms_per_text = (time.perf_counter() - started) * 1000 / len(batch)
        for doc, vector in zip(batch, vectors, strict=True):
            await self._repository.put(doc["_id"], self._provider.model_id, vector)
        await self._repository.dequeue([d["_id"] for d in batch])
        slow = ms_per_text > self._slow_ms
        if slow:
            logger.warning("embedding_slow_fallback", ms_per_text=round(ms_per_text, 1))
        await self._repository.set_state(
            slow, "too slow on this machine" if slow else None, ms_per_text
        )
        return len(batch)

    async def status(self) -> dict[str, object]:
        state = await self._repository.get_state()
        return {
            "provider": self._provider.model_id,
            "dense": self._provider.dense,
            "queue_size": await self._repository.queue_size(),
            "degraded": bool(state.get("degraded")),
            "reason": state.get("reason"),
            "ms_per_text": state.get("ms_per_text"),
        }

    async def reset(self) -> None:
        await self._repository.set_state(False, None, None)
        self._degraded_cache = (0.0, False)
