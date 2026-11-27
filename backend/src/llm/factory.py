from google import genai
from google.genai import types

from llm.client import LLMClient
from llm.gemini_client import GeminiClient
from llm.gemini_embedding_client import GeminiEmbeddingClient
from llm.embeddings import EmbeddingClient

SDK_ATTEMPTS = 1


class LLMClientFactory:
    def __init__(self, api_key: str, timeout_seconds: float) -> None:
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=SDK_ATTEMPTS)
            ),
        )
        self._timeout_seconds = timeout_seconds

    def create(self, model: str) -> LLMClient:
        return GeminiClient(self._client, model, self._timeout_seconds)

    def create_embedding_client(self, model: str) -> EmbeddingClient:
        return GeminiEmbeddingClient(self._client, model, self._timeout_seconds)
