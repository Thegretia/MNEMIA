"""OpenRouter's OpenAI-compatible chat completions client."""

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend.core.config import Settings
from backend.services.chatbot.errors import ChatConfigurationError, ChatProviderError


class OpenRouterChatClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def complete(
        self, messages: list[dict[str, str]], *, session_id: str | None = None
    ) -> tuple[str, dict[str, Any]]:
        secret = self.settings.openrouter_api_key
        if secret is None or not secret.get_secret_value().strip():
            raise ChatConfigurationError("OPENROUTER_API_KEY n’est pas configurée.")

        payload: dict[str, Any] = {
            "model": self.settings.openrouter_chat_model,
            "messages": messages,
            "max_tokens": self.settings.openrouter_max_tokens,
            # Low effort leaves room for visible text on models with reasoning support.
            "reasoning": {"effort": self.settings.openrouter_reasoning_effort},
            "stream": False,
        }
        fallback_models = self.settings.openrouter_fallback_model_list
        if fallback_models:
            # All configured fallbacks are free endpoints; OpenRouter can switch
            # if the primary model is down or rate-limited within the same request.
            payload["models"] = fallback_models
        provider_preferences: dict[str, Any] = {"require_parameters": True}
        if self.settings.openrouter_deny_provider_data_collection:
            # Prefer endpoints that do not retain prompts or use them for training.
            # If none can serve the chosen model, fail rather than silently relaxing this.
            provider_preferences["data_collection"] = "deny"
        payload["provider"] = provider_preferences
        if session_id:
            # Keep related turns grouped and let OpenRouter keep routing stable
            # where its selected free endpoint supports sticky sessions.
            payload["session_id"] = session_id

        request = Request(
            f"{self.settings.openrouter_api_base_url.rstrip('/')}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {secret.get_secret_value()}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.settings.openrouter_timeout_seconds) as response:
                body = response.read()
        except HTTPError as exc:
            response_headers = exc.headers
            # Provider error bodies may contain prompt or account details; do not echo them.
            raise ChatProviderError(
                f"OpenRouter a refusé la requête (HTTP {exc.code}).",
                status_code=exc.code,
                retry_after=response_headers.get("Retry-After") if response_headers else None,
                rate_limit_limit=(
                    response_headers.get("X-RateLimit-Limit") if response_headers else None
                ),
                rate_limit_remaining=(
                    response_headers.get("X-RateLimit-Remaining") if response_headers else None
                ),
                rate_limit_reset=(
                    response_headers.get("X-RateLimit-Reset") if response_headers else None
                ),
            ) from exc
        except (TimeoutError, URLError) as exc:
            raise ChatProviderError("OpenRouter est injoignable ou a dépassé le délai.") from exc

        try:
            response_data = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ChatProviderError("OpenRouter a renvoyé une réponse JSON invalide.") from exc
        if not isinstance(response_data, dict):
            raise ChatProviderError("OpenRouter a renvoyé une réponse inattendue.")

        choices = response_data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ChatProviderError("OpenRouter n’a pas renvoyé de réponse exploitable.")
        choice = choices[0]
        message = choice.get("message")
        if not isinstance(message, dict):
            raise ChatProviderError("OpenRouter a renvoyé un message invalide.")
        # Return only the final answer, never a separate reasoning field.
        content = message.get("content")
        if isinstance(content, str):
            answer = content.strip()
        elif isinstance(content, list):
            answer = "\n".join(
                part["text"].strip()
                for part in content
                if isinstance(part, dict)
                and part.get("type") in {"text", "output_text"}
                and isinstance(part.get("text"), str)
                and part["text"].strip()
            )
        else:
            answer = ""
        if not answer:
            finish_reason = choice.get("finish_reason")
            if finish_reason == "length":
                raise ChatProviderError(
                    "Le modèle OpenRouter a utilisé tout le budget de sortie sans fournir de réponse finale. "
                    "Réessaie; si cela se répète, vérifie le modèle configuré et son mode de raisonnement."
                )
            reason = f" (finish_reason={finish_reason})" if isinstance(finish_reason, str) else ""
            raise ChatProviderError(f"OpenRouter n’a pas renvoyé de texte final{reason}.")
        usage = response_data.get("usage")
        metadata = dict(usage) if isinstance(usage, dict) else {}
        if isinstance(response_data.get("model"), str):
            metadata["served_model"] = response_data["model"]
        if isinstance(response_data.get("provider"), str):
            metadata["served_provider"] = response_data["provider"]
        return answer, metadata
