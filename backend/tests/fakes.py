import asyncio
import hashlib
import math
import re
import sys
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass

from analysis.schemas import (
    FluencyAssessment,
    FocusPoint,
    GrammarTriage,
    PersonaFact,
    SessionAnalysisResult,
    SkillObservation,
    TaskCompletion,
)
from llm.client import ChatMessage
from llm.exceptions import LLMResponseError, LLMUnavailableError
from llm.embeddings import EMBEDDING_DIMENSIONS, EmbeddingDocument
from mcp_server.exceptions import McpUnavailableError
from mcp_server.schemas import ScenarioContent
from mcp_server.tools import CadenceTools


def reply_deltas(reply: str) -> list[str]:
    return re.findall(r"\S+\s*", reply)


@dataclass(frozen=True)
class LLMRequest:
    system_instruction: str
    messages: tuple[ChatMessage, ...]


def analysis_result(
    skill_observations: list[SkillObservation] | None = None,
    new_facts: list[PersonaFact] | None = None,
) -> SessionAnalysisResult:
    return SessionAnalysisResult(
        grammar_findings=[],
        vocabulary_findings=[],
        fluency_findings=FluencyAssessment(summary="Steady, with a few pauses."),
        task_completion=TaskCompletion(goals=[]),
        focus_points=[
            FocusPoint(
                text="Practice past-tense verbs",
                evidence="Yesterday I go to the office.",
            )
        ],
        skill_observations=skill_observations or [],
        new_facts=new_facts or [],
    )


class FakeLLMClient:
    def __init__(
        self,
        reply: str = "Tell me more.",
        analysis: SessionAnalysisResult | None = None,
        triaged_skill_keys: list[str] | None = None,
    ) -> None:
        self._reply = reply
        self._analysis = analysis or analysis_result()
        self._triage = GrammarTriage(skill_keys=triaged_skill_keys or [])
        self.requests: list[LLMRequest] = []

    async def stream(
        self, system_instruction: str, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[str]:
        self.requests.append(LLMRequest(system_instruction, tuple(messages)))
        for delta in reply_deltas(self._reply):
            yield delta

    async def generate_structured(
        self,
        system_instruction: str,
        messages: Sequence[ChatMessage],
        schema: type,
    ) -> SessionAnalysisResult | GrammarTriage:
        self.requests.append(LLMRequest(system_instruction, tuple(messages)))
        if schema is GrammarTriage:
            return self._triage
        return self._analysis


class SequencedAnalysisLLMClient(FakeLLMClient):
    def __init__(self, analyses: list[SessionAnalysisResult]) -> None:
        super().__init__()
        self._analyses = iter(analyses)

    async def generate_structured(
        self,
        system_instruction: str,
        messages: Sequence[ChatMessage],
        schema: type,
    ) -> SessionAnalysisResult | GrammarTriage:
        if schema is GrammarTriage:
            return await super().generate_structured(
                system_instruction, messages, schema
            )
        self.requests.append(LLMRequest(system_instruction, tuple(messages)))
        return next(self._analyses)


class FlakyLLMClient(FakeLLMClient):
    def __init__(
        self,
        reply: str,
        fail_times: int,
        error: Exception = LLMResponseError("transient failure"),
    ) -> None:
        super().__init__(reply)
        self._fail_times = fail_times
        self._error = error
        self.call_count = 0

    async def stream(
        self, system_instruction: str, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[str]:
        self.call_count += 1
        if self.call_count <= self._fail_times:
            raise self._error
        async for delta in super().stream(system_instruction, messages):
            yield delta


class FailingLLMClient(FlakyLLMClient):
    def __init__(self) -> None:
        super().__init__(
            "", fail_times=sys.maxsize, error=RuntimeError("the model is unavailable")
        )


class FailingAnalysisLLMClient(FakeLLMClient):
    async def generate_structured(
        self,
        system_instruction: str,
        messages: Sequence[ChatMessage],
        schema: type,
    ) -> SessionAnalysisResult:
        raise RuntimeError("the analysis model is unavailable")


class FakeLLMClientFactory:
    def __init__(self, client: FakeLLMClient) -> None:
        self._client = client

    def create(self, _model: str) -> FakeLLMClient:
        return self._client

    def create_embedding_client(self, _model: str) -> "FakeEmbeddingClient":
        return FakeEmbeddingClient()


def fake_embedding(text: str) -> list[float]:
    vector = [0.0] * EMBEDDING_DIMENSIONS
    for word in re.findall(r"[a-z']+", text.lower()):
        digest = hashlib.sha256(word.encode()).digest()
        vector[int.from_bytes(digest[:4]) % EMBEDDING_DIMENSIONS] += 1.0
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


class FakeEmbeddingClient:
    def __init__(self, model: str = "embedding-model") -> None:
        self.model = model
        self.document_calls: list[tuple[EmbeddingDocument, ...]] = []
        self.queries: list[str] = []

    async def embed_documents(
        self, documents: Sequence[EmbeddingDocument]
    ) -> list[list[float]]:
        self.document_calls.append(tuple(documents))
        return [fake_embedding(f"{item.title or ''} {item.text}") for item in documents]

    async def embed_query(self, text: str) -> list[float]:
        self.queries.append(text)
        return fake_embedding(text)


class UnavailableEmbeddingClient(FakeEmbeddingClient):
    async def embed_query(self, text: str) -> list[float]:
        raise LLMUnavailableError("429 RESOURCE_EXHAUSTED")


class HangingEmbeddingClient(FakeEmbeddingClient):
    async def embed_query(self, text: str) -> list[float]:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")


class UnavailableContentTools(CadenceTools):
    async def search_scenario_content(
        self, scenario_id: str, query: str, limit: int
    ) -> list[ScenarioContent]:
        raise McpUnavailableError()


class HangingContentTools(CadenceTools):
    async def search_scenario_content(
        self, scenario_id: str, query: str, limit: int
    ) -> list[ScenarioContent]:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")
