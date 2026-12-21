"""Small OpenAI-compatible client for Groq chat completions."""

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend.core.config import Settings
from backend.services.chatbot.errors import ChatConfigurationError, ChatProviderError


class GroqChatClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _post(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        secret = self.settings.groq_api_key
        if secret is None or not secret.get_secret_value().strip():
            raise ChatConfigurationError("GROQ_API_KEY n’est pas configurée.")

        request = Request(
            f"{self.settings.groq_api_base_url.rstrip('/')}/{endpoint.lstrip('/')}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {secret.get_secret_value()}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.settings.groq_timeout_seconds) as response:
                body = response.read()
        except HTTPError as exc:
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            # Do not return provider bodies: they can contain request details.
            raise ChatProviderError(
                f"Groq a refusé la requête (HTTP {exc.code}).",
                status_code=exc.code,
                retry_after=retry_after,
            ) from exc
        except (TimeoutError, URLError) as exc:
            raise ChatProviderError("Groq est injoignable ou a dépassé le délai.") from exc

        try:
            value = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ChatProviderError("Groq a renvoyé une réponse JSON invalide.") from exc
        if not isinstance(value, dict):
            raise ChatProviderError("Groq a renvoyé une réponse inattendue.")
        return value

    def complete(
        self, messages: list[dict[str, str]], *, session_id: str | None = None
    ) -> tuple[str, dict[str, Any]]:
        response = self._post(
            "/chat/completions",
            {
                "model": self.settings.groq_chat_model,
                "messages": messages,
                "temperature": 0.1,
                "max_completion_tokens": self.settings.groq_max_completion_tokens,
                "reasoning_effort": "low",
                "include_reasoning": False,
                "stream": False,
            },
        )
        choices = response.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ChatProviderError("Groq n’a pas renvoyé de réponse exploitable.")
        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise ChatProviderError("Groq a renvoyé un message invalide.")
        content = message.get("content")
        answer = content.strip() if isinstance(content, str) else ""
        if not answer:
            raise ChatProviderError("Groq a renvoyé une réponse vide.")
        usage = response.get("usage")
        return answer, usage if isinstance(usage, dict) else {}
