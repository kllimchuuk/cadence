from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True)
class ChatMessage:
    role: MessageRole
    content: str


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str | None
    name: str
    arguments: dict[str, Any]


ToolExecutor = Callable[[ToolCall], Awaitable[dict[str, Any]]]


class LLMClient(Protocol):
    def stream(
        self, system_instruction: str, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[str]:
        raise NotImplementedError()

    async def generate_structured(
        self,
        system_instruction: str,
        messages: Sequence[ChatMessage],
        schema: type[SchemaT],
    ) -> SchemaT:
        raise NotImplementedError()

    async def generate_with_tools(
        self,
        system_instruction: str,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSpec],
        execute: ToolExecutor,
        max_steps: int,
    ) -> str:
        raise NotImplementedError()
