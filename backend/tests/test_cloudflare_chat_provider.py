import json
from io import BytesIO
from urllib.error import HTTPError

import pytest
from pydantic import SecretStr

from backend.core.config import Settings
from backend.services.chatbot.cloudflare import CloudflareChatClient
from backend.services.chatbot.errors import ChatProviderError
from backend.services.chatbot.provider import get_chat_provider


def _settings(**overrides) -> Settings:
    return Settings(
        _env_file=None,
        chat_provider="cloudflare",
        cloudflare_account_id="account-test-id",
        cloudflare_api_token=SecretStr("unit-test-cloudflare-token"),
        **overrides,
    )


def test_cloudflare_provider_selection_and_request(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return json.dumps(
                {
                    "model": "@cf/zai-org/glm-4.7-flash",
                    "choices": [{"message": {"content": "Réponse claire."}}],
                    "usage": {"prompt_tokens": 31, "completion_tokens": 5},
                }
            ).encode()

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = request.headers
        captured["payload"] = json.loads(request.data)
        captured["timeout"] = timeout
        return Response()

    settings = _settings()
    assert isinstance(get_chat_provider(settings), CloudflareChatClient)
    monkeypatch.setattr("backend.services.chatbot.cloudflare.urlopen", fake_urlopen)

    answer, usage = get_chat_provider(settings).complete(
        [{"role": "user", "content": "Explique simplement."}], session_id="ignored-session"
    )

    assert answer == "Réponse claire."
    assert usage["completion_tokens"] == 5
    assert captured["url"].endswith(
        "/accounts/account-test-id/ai/v1/chat/completions"
    )
    assert captured["headers"]["Authorization"] == "Bearer unit-test-cloudflare-token"
    assert captured["payload"]["model"] == "@cf/zai-org/glm-4.7-flash"
    assert captured["payload"]["options"] == {"rejectIfBusy": True}
    assert captured["timeout"] == settings.cloudflare_timeout_seconds


def test_cloudflare_provider_returns_retry_metadata_for_capacity_limit(monkeypatch):
    error = HTTPError(
        "https://api.cloudflare.com/test",
        429,
        "capacity",
        {"Retry-After": "20", "Ratelimit-Remaining": "0"},
        BytesIO(b'{"errors":[{"message":"private detail"}]}'),
    )
    monkeypatch.setattr(
        "backend.services.chatbot.cloudflare.urlopen",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(error),
    )

    with pytest.raises(ChatProviderError) as raised:
        CloudflareChatClient(_settings()).complete([{"role": "user", "content": "Salut"}])

    assert raised.value.status_code == 429
    assert raised.value.retry_after == "20"
    assert raised.value.rate_limit_remaining == "0"
    assert "private detail" not in str(raised.value)


def test_cloudflare_requires_account_and_token():
    with pytest.raises(ValueError, match="CLOUDFLARE_ACCOUNT_ID"):
        Settings(_env_file=None, chat_provider="cloudflare")
