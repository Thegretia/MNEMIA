"""Local multilingual embeddings with a persistent ONNX model cache."""

from functools import lru_cache
import math
from pathlib import Path
from typing import Any

from backend.core.config import Settings
from backend.services.chatbot.errors import ChatConfigurationError, ChatProviderError


@lru_cache(maxsize=2)
def _load_embedding_model(model_name: str, cache_dir: str, threads: int) -> Any:
    try:
        from fastembed import TextEmbedding
    except ImportError as exc:
        raise ChatConfigurationError(
            "FastEmbed n’est pas installé. Installe les dépendances de backend."
        ) from exc

    try:
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        return TextEmbedding(
            model_name=model_name,
            cache_dir=cache_dir,
            threads=threads,
            providers=["CPUExecutionProvider"],
            lazy_load=True,
        )
    except Exception as exc:
        raise ChatProviderError(
            "FastEmbed ne peut pas charger le modèle. Vérifie le cache, l’espace disque et l’accès réseau au premier démarrage."
        ) from exc


class FastEmbedClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def model(self) -> Any:
        return _load_embedding_model(
            self.settings.fastembed_model,
            str(self.settings.fastembed_cache_dir),
            self.settings.fastembed_threads,
        )

    def token_count(self, text: str) -> int:
        """Count using the same tokenizer as the selected FastEmbed model."""
        try:
            return int(self.model.token_count(text))
        except ChatConfigurationError:
            raise
        except ChatProviderError:
            raise
        except Exception as exc:
            raise ChatProviderError(
                "FastEmbed ne peut pas compter les tokens du modèle configuré."
            ) from exc

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            vectors = [
                [float(value) for value in vector]
                for vector in self.model.embed(texts, batch_size=16)
            ]
        except (ChatConfigurationError, ChatProviderError):
            raise
        except Exception as exc:
            raise ChatProviderError("FastEmbed n’a pas pu produire les embeddings.") from exc
        if len(vectors) != len(texts) or any(not vector for vector in vectors):
            raise ChatProviderError("FastEmbed a renvoyé des vecteurs incomplets.")
        dimensions = {len(vector) for vector in vectors}
        if len(dimensions) != 1 or any(
            not math.isfinite(value) for vector in vectors for value in vector
        ):
            raise ChatProviderError("FastEmbed a renvoyé des vecteurs incohérents.")
        return vectors
