from collections.abc import AsyncIterator, Sequence
from typing import Any

from google import genai
from google.genai import types

from llm.client import (
    ChatMessage,
    MessageRole,
    SchemaT,
    ToolCall,
    ToolExecutor,
    ToolSpec,
)
from llm.exceptions import LLMResponseError
from llm.gemini_call import call_gemini

_GEMINI_ROLES = {MessageRole.USER: "user", MessageRole.ASSISTANT: "model"}


def _to_contents(messages: Sequence[ChatMessage]) -> list[types.Content]:
    return [
        types.Content(
            role=_GEMINI_ROLES[message.role], parts=[types.Part(text=message.content)]
        )
        for message in messages
    ]


def _diagnose(response: types.GenerateContentResponse | None) -> str:
    if response is None:
        return "empty stream"
    feedback = response.prompt_feedback
    if feedback is not None and feedback.block_reason:
        return f"prompt blocked: {feedback.block_reason}"
    if response.candidates:
        return f"finish_reason={response.candidates[0].finish_reason}"
    return "no candidates returned"


def _inline_refs(node: Any, definitions: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        return _inline_object(node, definitions)
    if isinstance(node, list):
        return [_inline_refs(item, definitions) for item in node]
    return node


def _inline_object(node: dict[str, Any], definitions: dict[str, Any]) -> Any:
    if "$ref" in node:
        return _inline_refs(definitions[node["$ref"].rsplit("/", 1)[-1]], definitions)
    return {
        key: _inline_refs(value, definitions)
        for key, value in node.items()
        if key != "$defs"
    }


def _declarations(tools: Sequence[ToolSpec]) -> list[types.FunctionDeclaration]:
    return [
        types.FunctionDeclaration(
            name=tool.name,
            description=tool.description,
            parameters_json_schema=_inline_refs(
                tool.input_schema, tool.input_schema.get("$defs", {})
            ),
        )
        for tool in tools
    ]


async def _answer_calls(
    calls: Sequence[types.FunctionCall], execute: ToolExecutor
) -> types.Content:
    parts = []
    for call in calls:
        result = await execute(
            ToolCall(call.id, call.name or "", dict(call.args or {}))
        )
        parts.append(
            types.Part(
                function_response=types.FunctionResponse(
                    id=call.id, name=call.name, response=result
                )
            )
        )
    return types.Content(role="user", parts=parts)


def _tool_config(
    system_instruction: str, tools: Sequence[ToolSpec]
) -> types.GenerateContentConfig:
    return types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=[types.Tool(function_declarations=_declarations(tools))],
        tool_config=types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(
                mode=types.FunctionCallingConfigMode.AUTO
            )
        ),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )


class GeminiClient:
    def __init__(
        self, client: genai.Client, model: str, timeout_seconds: float
    ) -> None:
        self._client = client
        self._model = model
        self._timeout_seconds = timeout_seconds

    async def stream(
        self, system_instruction: str, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[str]:
        chunks = await call_gemini(
            self._client.aio.models.generate_content_stream(
                model=self._model,
                contents=_to_contents(messages),
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction
                ),
            ),
            self._timeout_seconds,
        )
        last_chunk = None
        produced_text = False
        while (chunk := await self._next_chunk(chunks)) is not None:
            last_chunk = chunk
            if chunk.text:
                produced_text = True
                yield chunk.text
        if not produced_text:
            raise LLMResponseError(f"no text ({_diagnose(last_chunk)})")

    async def generate_structured(
        self,
        system_instruction: str,
        messages: Sequence[ChatMessage],
        schema: type[SchemaT],
    ) -> SchemaT:
        response = await call_gemini(
            self._client.aio.models.generate_content(
                model=self._model,
                contents=_to_contents(messages),
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            ),
            self._timeout_seconds,
        )
        if response.parsed is None:
            raise LLMResponseError(
                f"no parseable {schema.__name__} ({_diagnose(response)})"
            )
        return response.parsed

    async def generate_with_tools(
        self,
        system_instruction: str,
        messages: Sequence[ChatMessage],
        tools: Sequence[ToolSpec],
        execute: ToolExecutor,
        max_steps: int,
    ) -> str:
        config = _tool_config(system_instruction, tools)
        contents = _to_contents(messages)
        for _ in range(max_steps):
            response = await self._generate_with_content(contents, config)
            calls = response.function_calls or []
            if not calls:
                return response.text or ""
            contents.append(response.candidates[0].content)
            contents.append(await _answer_calls(calls, execute))
        return ""

    async def _generate_with_content(
        self, contents: list[types.Content], config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse:
        response = await call_gemini(
            self._client.aio.models.generate_content(
                model=self._model, contents=contents, config=config
            ),
            self._timeout_seconds,
        )
        if not response.candidates or response.candidates[0].content is None:
            raise LLMResponseError(f"no content ({_diagnose(response)})")
        return response

    async def _next_chunk(
        self, chunks: AsyncIterator[types.GenerateContentResponse]
    ) -> types.GenerateContentResponse | None:
        try:
            return await call_gemini(anext(chunks), self._timeout_seconds)
        except StopAsyncIteration:
            return None
