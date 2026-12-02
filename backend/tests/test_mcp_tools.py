import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from mcp_server.tools import CadenceTools
from persona.repository import PersonaMemoryRepositoryImpl
from rag.entries import ContentEntry, EmbeddedEntry
from rag.models import Corpus
from rag.repository import ContentChunkRepositoryImpl
from users.repository import UserRepositoryImpl
from weaknesses.models import WeaknessCategory
from weaknesses.repository import WeaknessRecordRepositoryImpl

from tests.fakes import FakeEmbeddingClient, fake_embedding

MODEL = "embedding-model"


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


@pytest.fixture
def tools(session_factory: async_sessionmaker[AsyncSession]) -> CadenceTools:
    return CadenceTools(session_factory, FakeEmbeddingClient(MODEL))


async def _store(session: AsyncSession, entry: ContentEntry) -> None:
    await ContentChunkRepositoryImpl(session).upsert_many(
        [EmbeddedEntry(entry, fake_embedding(f"{entry.title} {entry.content}"), MODEL)]
    )


@pytest.mark.asyncio
async def test_active_weaknesses_are_not_visible_to_another_user(
    session: AsyncSession,
    tools: CadenceTools,
    user_id: uuid.UUID,
    other_user_id: uuid.UUID,
) -> None:
    await WeaknessRecordRepositoryImpl(session).create(
        user_id, WeaknessCategory.GRAMMAR, "irregular_past_forms"
    )

    assert await tools.get_active_weaknesses(other_user_id) == []

    mine = await tools.get_active_weaknesses(user_id)
    assert [item.skill_key for item in mine] == ["irregular_past_forms"]
    assert mine[0].category == "grammar"
    assert mine[0].state == "active"


@pytest.mark.asyncio
async def test_a_persona_memory_is_not_visible_to_another_user(
    session: AsyncSession,
    tools: CadenceTools,
    user_id: uuid.UUID,
    other_user_id: uuid.UUID,
) -> None:
    await PersonaMemoryRepositoryImpl(session).create(
        user_id, "job_interview", ["Works as a nurse"]
    )

    assert await tools.get_persona_memory(other_user_id, "job_interview") is None

    memory = await tools.get_persona_memory(user_id, "job_interview")
    assert memory is not None
    assert memory.facts == ["Works as a nurse"]


@pytest.mark.asyncio
async def test_a_missing_persona_memory_is_none(
    tools: CadenceTools, user_id: uuid.UUID
) -> None:
    assert await tools.get_persona_memory(user_id, "job_interview") is None


@pytest.mark.asyncio
async def test_scenario_content_search_is_limited_to_the_scenario(
    session: AsyncSession, tools: CadenceTools
) -> None:
    await _store(
        session,
        ContentEntry(
            corpus=Corpus.SCENARIO_CONTENT,
            scenario_id="job_interview",
            title="Experience",
            content="ask about experience",
        ),
    )
    await _store(
        session,
        ContentEntry(
            corpus=Corpus.SCENARIO_CONTENT,
            scenario_id="daily_standup",
            title="Blockers",
            content="ask about blockers",
        ),
    )

    found = await tools.search_scenario_content("job_interview", "experience", 10)

    assert [item.title for item in found] == ["Experience"]


@pytest.mark.asyncio
async def test_grammar_reference_returns_only_the_requested_rules(
    session: AsyncSession, tools: CadenceTools
) -> None:
    for skill_key in ("irregular_past_forms", "articles"):
        await _store(
            session,
            ContentEntry(
                corpus=Corpus.GRAMMAR_REFERENCE,
                skill_key=skill_key,
                title=skill_key,
                content=f"rule for {skill_key}",
            ),
        )

    found = await tools.search_grammar_reference(["articles"])

    assert [(item.skill_key, item.content) for item in found] == [
        ("articles", "rule for articles")
    ]
