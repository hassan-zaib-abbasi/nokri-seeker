import time
from abc import ABC, abstractmethod
from typing import Any

from app.core.config import Settings
from app.core.logging import get_logger
from app.core.registry import Registry

logger = get_logger(__name__)


class EmbeddingProvider(ABC):
    """Dense providers turn text into vectors; non-dense providers defer to TF-IDF."""

    dense: bool = True

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    @abstractmethod
    def model_id(self) -> str: ...

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]: ...

    def unload_if_idle(self) -> None:
        return None


embedding_providers: Registry[type[EmbeddingProvider]] = Registry("embedding provider")


@embedding_providers.register("fastembed")
class FastEmbedProvider(EmbeddingProvider):
    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self._model: Any = None
        self._last_used = 0.0

    @property
    def model_id(self) -> str:
        return f"fastembed:{self.settings.EMBEDDING_MODEL}"

    def _load(self) -> Any:
        if self._model is None:
            from fastembed import TextEmbedding

            logger.info("embedding_model_loading", model=self.settings.EMBEDDING_MODEL)
            self._model = TextEmbedding(
                model_name=self.settings.EMBEDDING_MODEL,
                cache_dir=str(self.settings.EMBEDDING_CACHE_DIR),
                threads=self.settings.EMBEDDING_THREADS,
            )
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        model = self._load()
        self._last_used = time.monotonic()
        vectors = model.embed(texts, batch_size=self.settings.EMBEDDING_BATCH_SIZE)
        return [vector.tolist() for vector in vectors]

    def unload_if_idle(self) -> None:
        idle_seconds = self.settings.EMBEDDING_IDLE_UNLOAD_MINUTES * 60
        if self._model is not None and time.monotonic() - self._last_used > idle_seconds:
            self._model = None
            logger.info("embedding_model_unloaded")


@embedding_providers.register("tfidf")
class TfidfProvider(EmbeddingProvider):
    dense = False

    @property
    def model_id(self) -> str:
        return "tfidf"

    def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError("TF-IDF scores pairs directly; it has no standalone vectors")


@embedding_providers.register("none")
class DisabledProvider(TfidfProvider):
    @property
    def model_id(self) -> str:
        return "none"
