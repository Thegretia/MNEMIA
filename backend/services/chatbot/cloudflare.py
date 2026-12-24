"""Cloudflare Workers AI chat completions client."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend.core.config import Settings
from backend.services.chatbot.errors import ChatConfigurationError, ChatProviderError


class CloudflareChatClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def complete(
        self, messages: list[dict[str, str]], *, session_id: str | None = None
    ) -> tuple[str, dict[str, Any]]:
        del session_id  # Workers AI Chat Completions does not use provider session IDs.
        account_id = (self.settings.cloudflare_account_id or "").strip()
        token = self.settings.cloudflare_api_token
        if not account_id or token is None or not token.get_secret_value().strip():
            raise ChatConfigurationError(
                "CLOUDFLARE_ACCOUNT_ID et CLOUDFLARE_API_TOKEN doivent être configurés."
            )

        payload = {
            "model": self.settings.cloudflare_chat_model,
            "messages": messages,
            "max_tokens": self.settings.cloudflare_max_tokens,
            "temperature": 0.1,
            "stream": False,
            # Fail promptly under provider load so the API returns a useful 503.
            "options": {"rejectIfBusy": True},
        }
        endpoint = (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{account_id}/ai/v1/chat/completions"
        )
        request = Request(
            endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token.get_secret_value()}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.settings.cloudflare_timeout_seconds) as response:
                body = response.read()
        except HTTPError as error:
            headers = error.headers
            raise ChatProviderError(
                f"Cloudflare Workers AI a refusé la requête (HTTP {error.code}).",
                status_code=error.code,
                retry_after=headers.get("Retry-After") if headers else None,
                rate_limit_limit=headers.get("Ratelimit-Limit") if headers else None,
                rate_limit_remaining=headers.get("Ratelimit-Remaining") if headers else None,
                rate_limit_reset=headers.get("Ratelimit-Reset") if headers else None,
            ) from error
        except (TimeoutError, URLError) as error:
            raise ChatProviderError(
                "Cloudflare Workers AI est injoignable ou a dépassé le délai."
            ) from error

        try:
            data = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ChatProviderError(
                "Cloudflare Workers AI a renvoyé une réponse JSON invalide."
            ) from error
        if not isinstance(data, dict):
            raise ChatProviderError("Cloudflare Workers AI a renvoyé une réponse inattendue.")

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ChatProviderError("Cloudflare Workers AI n’a pas renvoyé de réponse exploitable.")
        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise ChatProviderError("Cloudflare Workers AI a renvoyé un message invalide.")
        content = message.get("content")
        if isinstance(content, str):
            answer = content.strip()
        elif isinstance(content, list):
            answer = "\n".join(
                item["text"].strip()
                for item in content
                if isinstance(item, dict)
                and item.get("type") in {"text", "output_text"}
                and isinstance(item.get("text"), str)
                and item["text"].strip()
            )
        else:
            answer = ""
        if not answer:
            reason = choices[0].get("finish_reason")
            suffix = f" (finish_reason={reason})" if isinstance(reason, str) else ""
            raise ChatProviderError(
                f"Cloudflare Workers AI n’a pas renvoyé de texte final{suffix}."
            )

        usage = data.get("usage")
        metadata = dict(usage) if isinstance(usage, dict) else {}
        if isinstance(data.get("model"), str):
            metadata["served_model"] = data["model"]
        return answer, metadata
