import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator

import httpx2
import pytest
import pytest_asyncio
import uvicorn
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from mcp_server.caller_token import CallerTokens
from mcp_server.client import McpToolClient
from mcp_server.exceptions import McpUnavailableError
from mcp_server.server import build_mcp_app
from mcp_server.tools import CadenceTools
from persona.repository import PersonaMemoryRepositoryImpl
from rag.entries import ContentEntry, EmbeddedEntry
from rag.models import Corpus
from rag.repository import ContentChunkRepositoryImpl
from users.repository import UserRepositoryImpl
from weaknesses.models import WeaknessCategory
from weaknesses.repository import WeaknessRecordRepositoryImpl

from tests.fakes import FakeEmbeddingClient, fake_embedding

TOKEN = "service-token"
CALLER_TOKENS = CallerTokens("caller-key", max_age_seconds=60)
MODEL = "embedding-model"
STARTUP_TIMEOUT_SECONDS = 5


async def _create_user(session: AsyncSession, nickname: str) -> uuid.UUID:
    user = await UserRepositoryImpl(session).create(
        email=f"{nickname}@cadence.test",
        first_name=nickname,
        last_name="Learner",
        nickname=nickname,
        hashed_password="hashed",
    )
    return user.id


@pytest_asyncio.fixture
async def user_id(session: AsyncSession) -> uuid.UUID:
    return await _create_user(session, "learner")


@pytest_asyncio.fixture
async def other_user_id(session: AsyncSession) -> uuid.UUID:
    return await _create_user(session, "other")


@pytest_asyncio.fixture
async def server_url(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[str]:
    tools = CadenceTools(session_factory, FakeEmbeddingClient(MODEL))
    app = build_mcp_app(tools, TOKEN, CALLER_TOKENS)
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning")
    )
    task = asyncio.create_task(server.serve())
    async with asyncio.timeout(STARTUP_TIMEOUT_SECONDS):
        while not server.started:
            await asyncio.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    try:
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        server.should_exit = True
        await task


def _headers(
    token: str | None = TOKEN, user: uuid.UUID | None = None
) -> dict[str, str]:
    headers = {}
    if token is not None:
        headers["authorization"] = f"Bearer {token}"
    if user is not None:
        headers["x-caller-token"] = CALLER_TOKENS.issue(user)
    return headers


async def _call(url: str, headers: dict[str, str], tool: str, arguments: dict):
    async with httpx2.AsyncClient(headers=headers) as http:
        async with Client(streamable_http_client(url, http_client=http)) as client:
            return await client.call_tool(tool, arguments)


@pytest.mark.asyncio
async def test_a_request_without_the_service_token_is_rejected(server_url: str) -> None:
    async with httpx2.AsyncClient() as http:
        missing = await http.post(server_url, json={})
        wrong = await http.post(
            server_url, json={}, headers=_headers(token="not-the-token")
        )

    assert missing.status_code == 401
    assert wrong.status_code == 401


@pytest.mark.asyncio
async def test_no_tool_takes_a_user_id_from_the_model(server_url: str) -> None:
    async with httpx2.AsyncClient(headers=_headers()) as http:
        async with Client(
            streamable_http_client(server_url, http_client=http)
        ) as client:
            listed = await client.list_tools()

    assert {tool.name for tool in listed.tools} == {
        "search_scenario_content",
        "search_grammar_reference",
        "get_active_weaknesses",
        "get_persona_memory",
    }
    for tool in listed.tools:
        assert "user_id" not in tool.input_schema.get("properties", {})


@pytest.mark.asyncio
async def test_active_weaknesses_come_from_the_caller_in_the_header(
    session: AsyncSession,
    server_url: str,
    user_id: uuid.UUID,
    other_user_id: uuid.UUID,
) -> None:
    await WeaknessRecordRepositoryImpl(session).create(
        user_id, WeaknessCategory.GRAMMAR, "irregular_past_forms"
    )

    mine = await _call(server_url, _headers(user=user_id), "get_active_weaknesses", {})
    theirs = await _call(
        server_url, _headers(user=other_user_id), "get_active_weaknesses", {}
    )

    assert not mine.is_error
    assert mine.structured_content["result"][0]["skill_key"] == "irregular_past_forms"
    assert not theirs.is_error
    assert theirs.structured_content["result"] == []


@pytest.mark.asyncio
async def test_persona_memory_comes_from_the_caller_in_the_header(
    session: AsyncSession,
    server_url: str,
    user_id: uuid.UUID,
    other_user_id: uuid.UUID,
) -> None:
    await PersonaMemoryRepositoryImpl(session).create(
        user_id, "job_interview", ["Works as a nurse"]
    )
    arguments = {"scenario_id": "job_interview"}

    mine = await _call(
        server_url, _headers(user=user_id), "get_persona_memory", arguments
    )
    theirs = await _call(
        server_url, _headers(user=other_user_id), "get_persona_memory", arguments
    )

    assert mine.structured_content["result"] == {"facts": ["Works as a nurse"]}
    assert theirs.structured_content["result"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "user_header",
    [
        None,
        "not-a-token",
        str(uuid.uuid4()),
        CallerTokens("other-key", max_age_seconds=60).issue(uuid.uuid4()),
    ],
)
async def test_a_learner_tool_without_a_valid_caller_is_an_error(
    server_url: str, user_header: str | None
) -> None:
    headers = _headers()
    if user_header is not None:
        headers["x-caller-token"] = user_header

    result = await _call(server_url, headers, "get_active_weaknesses", {})

    assert result.is_error


@pytest.mark.asyncio
async def test_corpus_tools_need_the_token_but_no_caller(
    session: AsyncSession, server_url: str
) -> None:
    entry = ContentEntry(
        corpus=Corpus.SCENARIO_CONTENT,
        scenario_id="job_interview",
        title="Experience",
        content="ask about experience",
    )
    await ContentChunkRepositoryImpl(session).upsert_many(
        [EmbeddedEntry(entry, fake_embedding("Experience ask about experience"), MODEL)]
    )

    result = await _call(
        server_url,
        _headers(),
        "search_scenario_content",
        {"scenario_id": "job_interview", "query": "experience", "limit": 5},
    )

    assert not result.is_error
    assert result.structured_content["result"][0]["title"] == "Experience"


@pytest.mark.asyncio
async def test_the_client_returns_only_the_callers_weaknesses(
    session: AsyncSession,
    server_url: str,
    user_id: uuid.UUID,
    other_user_id: uuid.UUID,
) -> None:
    await WeaknessRecordRepositoryImpl(session).create(
        user_id, WeaknessCategory.GRAMMAR, "irregular_past_forms"
    )
    client = McpToolClient(server_url, TOKEN, CALLER_TOKENS)

    mine = await client.get_active_weaknesses(user_id)
    theirs = await client.get_active_weaknesses(other_user_id)

    assert [item.skill_key for item in mine] == ["irregular_past_forms"]
    assert theirs == []


@pytest.mark.asyncio
async def test_the_client_returns_persona_memory_or_none(
    session: AsyncSession,
    server_url: str,
    user_id: uuid.UUID,
    other_user_id: uuid.UUID,
) -> None:
    await PersonaMemoryRepositoryImpl(session).create(
        user_id, "job_interview", ["Works as a nurse"]
    )
    client = McpToolClient(server_url, TOKEN, CALLER_TOKENS)

    mine = await client.get_persona_memory(user_id, "job_interview")
    theirs = await client.get_persona_memory(other_user_id, "job_interview")

    assert mine is not None and mine.facts == ["Works as a nurse"]
    assert theirs is None


@pytest.mark.asyncio
async def test_the_client_returns_corpus_content(
    session: AsyncSession, server_url: str
) -> None:
    entry = ContentEntry(
        corpus=Corpus.GRAMMAR_REFERENCE,
        skill_key="articles",
        title="Articles",
        content="use a before consonant sounds",
    )
    await ContentChunkRepositoryImpl(session).upsert_many(
        [EmbeddedEntry(entry, fake_embedding("Articles"), MODEL)]
    )
    client = McpToolClient(server_url, TOKEN, CALLER_TOKENS)

    rules = await client.search_grammar_reference(["articles"])
    scenario = await client.search_scenario_content("job_interview", "anything", 5)

    assert [rule.skill_key for rule in rules] == ["articles"]
    assert scenario == []


@pytest.mark.asyncio
async def test_a_wrong_token_is_reported_as_unavailable(
    server_url: str, user_id: uuid.UUID
) -> None:
    with pytest.raises(McpUnavailableError):
        await McpToolClient(
            server_url, "not-the-token", CALLER_TOKENS
        ).get_active_weaknesses(user_id)


@pytest.mark.asyncio
async def test_an_unreachable_server_is_reported_as_unavailable(
    user_id: uuid.UUID,
) -> None:
    with pytest.raises(McpUnavailableError):
        await McpToolClient(
            "http://127.0.0.1:9/mcp", TOKEN, CALLER_TOKENS
        ).get_active_weaknesses(user_id)


@pytest.mark.asyncio
async def test_every_tool_has_a_description_for_the_model(server_url: str) -> None:
    async with httpx2.AsyncClient(headers=_headers()) as http:
        async with Client(
            streamable_http_client(server_url, http_client=http)
        ) as client:
            listed = await client.list_tools()

    assert all(len(tool.description or "") > 40 for tool in listed.tools)


@pytest.mark.asyncio
async def test_the_grammar_tool_offers_only_the_closed_skill_vocabulary(
    server_url: str,
) -> None:
    specs = await McpToolClient(server_url, TOKEN, CALLER_TOKENS).list_tools(
        ["search_grammar_reference"]
    )

    schema = json.dumps(specs[0].input_schema)
    assert "articles" in schema
    assert "irregular_past_forms" in schema


@pytest.mark.asyncio
async def test_a_skill_key_outside_the_vocabulary_is_an_error(server_url: str) -> None:
    result = await _call(
        server_url,
        _headers(),
        "search_grammar_reference",
        {"skill_keys": ["made_up_skill"]},
    )

    assert result.is_error


@pytest.mark.asyncio
@pytest.mark.parametrize("limit", [0, 1000])
async def test_the_scenario_search_limit_is_bounded(
    server_url: str, limit: int
) -> None:
    result = await _call(
        server_url,
        _headers(),
        "search_scenario_content",
        {"scenario_id": "job_interview", "query": "q", "limit": limit},
    )

    assert result.is_error


@pytest.mark.asyncio
async def test_the_client_lists_only_the_requested_tools(server_url: str) -> None:
    specs = await McpToolClient(server_url, TOKEN, CALLER_TOKENS).list_tools(
        ["get_active_weaknesses", "search_grammar_reference"]
    )

    assert sorted(spec.name for spec in specs) == [
        "get_active_weaknesses",
        "search_grammar_reference",
    ]


@pytest.mark.asyncio
async def test_the_client_can_call_a_tool_by_name(
    session: AsyncSession, server_url: str, user_id: uuid.UUID
) -> None:
    await WeaknessRecordRepositoryImpl(session).create(
        user_id, WeaknessCategory.GRAMMAR, "irregular_past_forms"
    )

    result = await McpToolClient(server_url, TOKEN, CALLER_TOKENS).call_tool(
        "get_active_weaknesses", {}, user_id
    )

    assert result[0]["skill_key"] == "irregular_past_forms"


@pytest.mark.asyncio
async def test_every_tool_call_is_logged_with_the_caller_but_not_the_query(
    server_url: str, user_id: uuid.UUID, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="mcp_server.server")

    await McpToolClient(server_url, TOKEN, CALLER_TOKENS).get_persona_memory(
        user_id, "job_interview"
    )
    await McpToolClient(server_url, TOKEN, CALLER_TOKENS).search_scenario_content(
        "job_interview", "a private fact about the learner", 5
    )

    lines = [record.getMessage() for record in caplog.records]
    assert any("get_persona_memory" in line and str(user_id) in line for line in lines)
    scenario = next(line for line in lines if "search_scenario_content" in line)
    assert "private fact" not in scenario
    assert "query_chars" in scenario
