"""Select chat generation and embedding providers independently."""

from backend.core.config import Settings
from backend.services.chatbot.cloudflare import CloudflareChatClient
from backend.services.chatbot.fastembed import FastEmbedClient
from backend.services.chatbot.groq import GroqChatClient
from backend.services.chatbot.mistral import MistralClient
from backend.services.chatbot.openrouter import OpenRouterChatClient
from backend.services.chatbot.ollama import OllamaClient


def get_chat_provider(
    settings: Settings,
) -> OpenRouterChatClient | GroqChatClient | MistralClient | OllamaClient | CloudflareChatClient:
    if settings.chat_provider == "openrouter":
        return OpenRouterChatClient(settings)
    if settings.chat_provider == "groq":
        return GroqChatClient(settings)
    if settings.chat_provider == "mistral":
        return MistralClient(settings)
    if settings.chat_provider == "cloudflare":
        return CloudflareChatClient(settings)
    return OllamaClient(settings)


def get_embedding_provider(settings: Settings) -> FastEmbedClient | MistralClient | OllamaClient:
    if settings.embedding_provider == "fastembed":
        return FastEmbedClient(settings)
    if settings.embedding_provider == "mistral":
        return MistralClient(settings)
    return OllamaClient(settings)
