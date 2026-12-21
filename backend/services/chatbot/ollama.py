"""HTTP client for local Ollama chat and embedding models."""

import json
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend.core.config import Settings
from backend.services.chatbot.errors import ChatProviderError


class OllamaClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _post(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        request = Request(
            f"{self.settings.ollama_base_url.rstrip('/')}/{endpoint.lstrip('/')}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.settings.ollama_timeout_seconds) as response:
                body = response.read()
        except HTTPError as exc:
            if exc.code == 404:
                raise ChatProviderError(
                    "Ollama ne trouve pas le modèle configuré. Lance `ollama pull <modèle>` pour le télécharger.",
                    status_code=404,
                ) from exc
            raise ChatProviderError(
                f"Ollama a refusé la requête (HTTP {exc.code}).", status_code=exc.code
            ) from exc
        except (TimeoutError, URLError) as exc:
            raise ChatProviderError(
                "Ollama est injoignable ou a dépassé le délai; vérifie que le service et le modèle sont lancés."
            ) from exc

        try:
            value = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ChatProviderError("Ollama a renvoyé une réponse JSON invalide.") from exc
        if not isinstance(value, dict):
            raise ChatProviderError("Ollama a renvoyé une réponse inattendue.")
        if value.get("error"):
            raise ChatProviderError(f"Ollama : {str(value['error'])[:300]}")
        return value

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = self._post(
            "/api/embed",
            {"model": self.settings.ollama_embedding_model, "input": texts},
        )
        embeddings = response.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise ChatProviderError("La réponse d’embeddings Ollama est incomplète.")
        vectors: list[list[float]] = []
        for embedding in embeddings:
            if not isinstance(embedding, list) or not embedding:
                raise ChatProviderError("Ollama a renvoyé un vecteur vide ou invalide.")
            try:
                vectors.append([float(number) for number in embedding])
            except (TypeError, ValueError) as exc:
                raise ChatProviderError("Ollama a renvoyé un vecteur invalide.") from exc
        if len({len(vector) for vector in vectors}) != 1:
            raise ChatProviderError("Les vecteurs Ollama n’ont pas tous la même dimension.")
        return vectors

    def complete(
        self, messages: list[dict[str, str]], *, session_id: str | None = None
    ) -> tuple[str, dict[str, Any]]:
        response = self._post(
            "/api/chat",
            {
                "model": self.settings.ollama_chat_model,
                "messages": messages,
                "stream": False,
                "think": False,
                "options": {
                    "temperature": 0.1,
                    "num_predict": self.settings.ollama_max_tokens,
                },
            },
        )
        message = response.get("message")
        if not isinstance(message, dict):
            raise ChatProviderError("Ollama n’a pas renvoyé de message.")
        content = message.get("content")
        answer = content.strip() if isinstance(content, str) else ""
        if not answer:
            raise ChatProviderError("Ollama a renvoyé une réponse vide.")
        done_reason = response.get("done_reason")
        if done_reason == "length":
            # Keep the response readable when the local model hits its output budget.
            boundaries = list(re.finditer(r"[.!?…](?=\s|$)", answer))
            if boundaries:
                answer = answer[: boundaries[-1].end()].rstrip()
            else:
                answer = " ".join(answer.split()[:80]).rstrip(" ,;:") + "…"
        usage = {
            key: response[key]
            for key in ("prompt_eval_count", "eval_count", "total_duration", "done_reason")
            if key in response
        }
        if done_reason == "length":
            usage["trimmed_to_sentence"] = True
        return answer, usage
