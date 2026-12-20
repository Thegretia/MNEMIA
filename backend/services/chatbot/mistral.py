"""Small REST client for Mistral embeddings and chat completions.

Using the HTTP API keeps this service independent from a provider SDK version and
makes it possible to replace the provider behind the same RAG service interface.
"""

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend.core.config import Settings
from backend.services.chatbot.errors import ChatConfigurationError, ChatProviderError


class MistralClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _post(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        secret = self.settings.mistral_api_key
        if secret is None or not secret.get_secret_value().strip():
            raise ChatConfigurationError("MISTRAL_API_KEY n’est pas configurée.")

        request = Request(
            f"{self.settings.mistral_api_base_url.rstrip('/')}/{endpoint.lstrip('/')}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {secret.get_secret_value()}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.settings.mistral_timeout_seconds) as response:
                body = response.read()
        except HTTPError as exc:
            # Never include request headers or the API key in the returned error.
            raise ChatProviderError(
                f"Mistral a refusé la requête (HTTP {exc.code}).", status_code=exc.code
            ) from exc
        except (TimeoutError, URLError) as exc:
            raise ChatProviderError("Mistral est injoignable ou a dépassé le délai.") from exc

        try:
            value = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ChatProviderError("Mistral a renvoyé une réponse JSON invalide.") from exc
        if not isinstance(value, dict):
            raise ChatProviderError("Mistral a renvoyé une réponse inattendue.")
        return value

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = self._post(
            "/embeddings",
            {"model": self.settings.mistral_embedding_model, "input": texts},
        )
        data = response.get("data")
        if not isinstance(data, list) or len(data) != len(texts):
            raise ChatProviderError("La réponse d’embeddings Mistral est incomplète.")
        if any(not isinstance(row, dict) for row in data):
            raise ChatProviderError("La réponse d’embeddings Mistral est invalide.")
        data.sort(key=lambda row: row.get("index", 0))
        vectors: list[list[float]] = []
        for item in data:
            vector = item.get("embedding")
            if not isinstance(vector, list) or not vector:
                raise ChatProviderError("Mistral a renvoyé un vecteur vide.")
            try:
                vectors.append([float(number) for number in vector])
            except (TypeError, ValueError) as exc:
                raise ChatProviderError("Mistral a renvoyé un vecteur invalide.") from exc
        dimensions = {len(vector) for vector in vectors}
        if len(dimensions) != 1:
            raise ChatProviderError("Les vecteurs Mistral n’ont pas tous la même dimension.")
        return vectors

    def complete(
        self, messages: list[dict[str, str]], *, session_id: str | None = None
    ) -> tuple[str, dict[str, Any]]:
        response = self._post(
            "/chat/completions",
            {
                "model": self.settings.mistral_chat_model,
                "messages": messages,
                "temperature": 0.1,
                "max_tokens": 700,
                "stream": False,
            },
        )
        choices = response.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ChatProviderError("Mistral n’a pas renvoyé de réponse.")
        if not isinstance(choices[0], dict):
            raise ChatProviderError("Mistral a renvoyé une réponse inattendue.")
        message = choices[0].get("message", {})
        if not isinstance(message, dict):
            raise ChatProviderError("Mistral a renvoyé un message invalide.")
        content = message.get("content")
        if isinstance(content, str):
            answer = content.strip()
        elif isinstance(content, list):
            answer = "".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            ).strip()
        else:
            answer = ""
        if not answer:
            raise ChatProviderError("Mistral a renvoyé une réponse vide.")
        usage = response.get("usage")
        return answer, usage if isinstance(usage, dict) else {}
