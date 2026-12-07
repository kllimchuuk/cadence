import asyncio
import hashlib
import math
import re
import sys
import uuid
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass

from analysis.schemas import (
    FluencyAssessment,
    FocusPoint,
    PersonaFact,
    SessionAnalysisResult,
    SkillObservation,
    TaskCompletion,
)
from llm.client import ChatMessage, ToolCall, ToolExecutor, ToolSpec
from llm.exceptions import LLMResponseError, LLMUnavailableError
from llm.embeddings import EMBEDDING_DIMENSIONS, EmbeddingDocument
from mcp_server.exceptions import McpToolError, McpUnavailableError
from mcp_server.schemas import MAX_SKILL_KEYS, ScenarioContent
from mcp_server.tools import CadenceTools
from weaknesses.models import WeaknessCategory
from weaknesses.skill_keys import SKILL_VOCABULARY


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
        tool_calls: list[ToolCall] | None = None,
    ) -> None:
        self._reply = reply
        self._analysis = analysis or analysis_result()
        self._tool_calls = tool_calls or []
        self.requests: list[LLMRequest] = []
        self.tool_results: list[dict] = []
        self.tools_offered: list[str] = []
        self.max_steps_seen: int | None = None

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
    ) -> SessionAnalysisResult:
        self.requests.append(LLMRequest(system_instruction, tuple(messages)))
        return self._analysis

    async def generate_with_tools(
        self,
        system_instruction: str,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSpec],
        execute: ToolExecutor,
        max_steps: int,
    ) -> str:
        self.requests.append(LLMRequest(system_instruction, tuple(messages)))
        self.tools_offered = [tool.name for tool in tools]
        self.max_steps_seen = max_steps
        for call in self._tool_calls[:max_steps]:
            self.tool_results.append(await execute(call))
        return ""


class SequencedAnalysisLLMClient(FakeLLMClient):
    def __init__(self, analyses: list[SessionAnalysisResult]) -> None:
        super().__init__()
        self._analyses = iter(analyses)

    async def generate_structured(
        self,
        system_instruction: str,
        messages: Sequence[ChatMessage],
        schema: type,
    ) -> SessionAnalysisResult:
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


GRAMMAR_TOOL_SPEC = ToolSpec(
    name="search_grammar_reference",
    description="Look up grammar rules.",
    input_schema={"type": "object"},
)
WEAKNESS_TOOL_SPEC = ToolSpec(
    name="get_active_weaknesses",
    description="List the skills tracked for the learner.",
    input_schema={"type": "object"},
)


def grammar_lookup(*skill_keys: str, call_id: str = "call-1") -> ToolCall:
    return ToolCall(
        call_id, "search_grammar_reference", {"skill_keys": list(skill_keys)}
    )


class InProcessAnalysisTools(CadenceTools):
    async def list_tools(self, names: Sequence[str]) -> list[ToolSpec]:
        specs = [WEAKNESS_TOOL_SPEC, GRAMMAR_TOOL_SPEC]
        return [spec for spec in specs if spec.name in names]

    async def search_grammar_reference(self, skill_keys):
        keys = list(skill_keys)
        vocabulary = SKILL_VOCABULARY[WeaknessCategory.GRAMMAR]
        if not 1 <= len(keys) <= MAX_SKILL_KEYS or not set(keys) <= vocabulary:
            raise McpToolError("search_grammar_reference")
        return await super().search_grammar_reference(keys)

    async def call_tool(self, name: str, arguments: dict, user_id: uuid.UUID) -> object:
        if name == "get_active_weaknesses":
            return await self._dump(self.get_active_weaknesses(user_id))
        if name == "search_grammar_reference":
            return await self._dump(self._grammar_lookup(name, arguments))
        if name == "get_persona_memory":
            return await self._persona_memory(user_id, arguments["scenario_id"])
        raise McpToolError(name)

    async def _grammar_lookup(self, name: str, arguments: dict) -> list:
        if not isinstance(arguments.get("skill_keys"), list):
            raise McpToolError(name)
        return await self.search_grammar_reference(arguments["skill_keys"])

    async def _persona_memory(self, user_id: uuid.UUID, scenario_id: str) -> object:
        memory = await self.get_persona_memory(user_id, scenario_id)
        return None if memory is None else memory.model_dump(mode="json")

    @staticmethod
    async def _dump(found) -> list:
        return [item.model_dump(mode="json") for item in await found]


class FlakyListToolsTools(InProcessAnalysisTools):
    def __init__(self, *args: object, fail_times: int) -> None:
        super().__init__(*args)
        self._fail_times = fail_times
        self.list_calls = 0

    async def list_tools(self, names: Sequence[str]) -> list[ToolSpec]:
        self.list_calls += 1
        if self.list_calls <= self._fail_times:
            raise McpUnavailableError()
        return await super().list_tools(names)


class UnavailableTools(InProcessAnalysisTools):
    async def list_tools(self, names: Sequence[str]) -> list[ToolSpec]:
        raise McpUnavailableError()


class FlakyPersonaTools(CadenceTools):
    def __init__(self, *args: object) -> None:
        super().__init__(*args)
        self.persona_calls = 0

    async def get_persona_memory(self, user_id: uuid.UUID, scenario_id: str):
        self.persona_calls += 1
        if self.persona_calls == 1:
            raise McpUnavailableError()
        return await super().get_persona_memory(user_id, scenario_id)
