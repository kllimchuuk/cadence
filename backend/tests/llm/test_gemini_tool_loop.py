import pytest
from google.genai import types

from llm.client import ChatMessage, MessageRole, ToolCall, ToolSpec
from llm.gemini_client import GeminiClient

TIMEOUT_SECONDS = 1
SYSTEM_INSTRUCTION = "Analyse the transcript."
MESSAGES = (ChatMessage(MessageRole.USER, "transcript"),)
SPEC = ToolSpec(
    name="search_grammar_reference",
    description="Look up grammar rules.",
    input_schema={
        "type": "object",
        "properties": {"skill_keys": {"type": "array", "items": {"type": "string"}}},
        "required": ["skill_keys"],
    },
)


def _call_part(call_id: str, name: str, args: dict, signature: bytes | None = None):
    return types.Part(
        function_call=types.FunctionCall(id=call_id, name=name, args=args),
        thought_signature=signature,
    )


def _response(*parts: types.Part) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[
            types.Candidate(content=types.Content(role="model", parts=list(parts)))
        ]
    )


def _text_response(text: str) -> types.GenerateContentResponse:
    return _response(types.Part(text=text))


class _ScriptedModels:
    def __init__(self, responses: list[types.GenerateContentResponse]) -> None:
        self._responses = iter(responses)
        self.requests: list[dict[str, object]] = []

    async def generate_content(self, **kwargs: object):
        self.requests.append({**kwargs, "contents": list(kwargs["contents"])})
        return next(self._responses)


class _Aio:
    def __init__(self, models: object) -> None:
        self.models = models


class _GenaiClient:
    def __init__(self, models: object) -> None:
        self.aio = _Aio(models)


def _client(models: _ScriptedModels) -> GeminiClient:
    return GeminiClient(_GenaiClient(models), "gemini-flash", TIMEOUT_SECONDS)


class _Executor:
    def __init__(self) -> None:
        self.calls: list[ToolCall] = []

    async def __call__(self, call: ToolCall) -> dict:
        self.calls.append(call)
        return {"result": f"done {call.name}"}


@pytest.mark.asyncio
async def test_a_tool_call_is_executed_and_its_result_goes_back_to_the_model() -> None:
    models = _ScriptedModels(
        [
            _response(
                _call_part(
                    "c1", SPEC.name, {"skill_keys": ["articles"]}, signature=b"sig"
                )
            ),
            _text_response("All done."),
        ]
    )
    executor = _Executor()

    final = await _client(models).generate_with_tools(
        SYSTEM_INSTRUCTION, MESSAGES, [SPEC], executor, max_steps=4
    )

    assert final == "All done."
    assert executor.calls == [ToolCall("c1", SPEC.name, {"skill_keys": ["articles"]})]
    second = models.requests[1]["contents"]
    assert [content.role for content in second] == ["user", "model", "user"]
    assert second[1].parts[0].thought_signature == b"sig"
    answer = second[2].parts[0].function_response
    assert (answer.id, answer.name) == ("c1", SPEC.name)
    assert answer.response == {"result": f"done {SPEC.name}"}


@pytest.mark.asyncio
async def test_parallel_calls_are_answered_together_in_the_order_asked() -> None:
    models = _ScriptedModels(
        [
            _response(
                _call_part("a", "first", {}, signature=b"sig"),
                _call_part("b", "second", {}),
            ),
            _text_response("ok"),
        ]
    )
    executor = _Executor()

    await _client(models).generate_with_tools(
        SYSTEM_INSTRUCTION, MESSAGES, [SPEC], executor, max_steps=4
    )

    answers = models.requests[1]["contents"][2].parts
    assert [part.function_response.id for part in answers] == ["a", "b"]
    assert [call.name for call in executor.calls] == ["first", "second"]


@pytest.mark.asyncio
async def test_the_tools_are_declared_from_their_schema_with_manual_calling() -> None:
    models = _ScriptedModels([_text_response("nothing to look up")])

    await _client(models).generate_with_tools(
        SYSTEM_INSTRUCTION, MESSAGES, [SPEC], _Executor(), max_steps=4
    )

    config = models.requests[0]["config"]
    declaration = config.tools[0].function_declarations[0]
    assert declaration.name == SPEC.name
    assert declaration.description == SPEC.description
    assert declaration.parameters_json_schema == SPEC.input_schema
    assert config.automatic_function_calling.disable is True
    assert config.tool_config.function_calling_config.mode == "AUTO"
    assert config.system_instruction == SYSTEM_INSTRUCTION


@pytest.mark.asyncio
async def test_the_loop_stops_at_the_step_limit_without_failing() -> None:
    models = _ScriptedModels(
        [_response(_call_part(f"c{step}", SPEC.name, {})) for step in range(10)]
    )
    executor = _Executor()

    final = await _client(models).generate_with_tools(
        SYSTEM_INSTRUCTION, MESSAGES, [SPEC], executor, max_steps=3
    )

    assert final == ""
    assert len(models.requests) == 3
    assert len(executor.calls) == 3


@pytest.mark.asyncio
async def test_schema_references_are_inlined_before_they_reach_gemini() -> None:
    spec = ToolSpec(
        name="search_grammar_reference",
        description="Look up grammar rules.",
        input_schema={
            "$defs": {"Skill": {"enum": ["articles", "modal_verbs"], "type": "string"}},
            "type": "object",
            "properties": {
                "skill_keys": {"type": "array", "items": {"$ref": "#/$defs/Skill"}}
            },
        },
    )
    models = _ScriptedModels([_text_response("nothing")])

    await _client(models).generate_with_tools(
        SYSTEM_INSTRUCTION, MESSAGES, [spec], _Executor(), max_steps=2
    )

    declared = models.requests[0]["config"].tools[0].function_declarations[0]
    schema = declared.parameters_json_schema
    assert "$defs" not in schema
    assert schema["properties"]["skill_keys"]["items"] == {
        "enum": ["articles", "modal_verbs"],
        "type": "string",
    }
