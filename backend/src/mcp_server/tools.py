import uuid
from collections.abc import Collection

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from llm.embeddings import EmbeddingClient
from mcp_server.schemas import (
    ActiveWeakness,
    GrammarRuleView,
    PersonaMemoryView,
    ScenarioContent,
)
from persona.repository import PersonaMemoryRepositoryImpl
from persona.service import PersonaService
from practice.repository import LearningSessionRepositoryImpl
from rag.repository import ContentChunkRepositoryImpl
from rag.service import ContentRetrievalService, GrammarReferenceService
from weaknesses.repository import WeaknessRecordRepositoryImpl
from weaknesses.service import WeaknessService


class CadenceTools:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        embedder: EmbeddingClient,
    ) -> None:
        self._session_factory = session_factory
        self._embedder = embedder

    async def search_scenario_content(
        self, scenario_id: str, query: str, limit: int
    ) -> list[ScenarioContent]:
        async with self._session_factory() as session:
            chunks = await ContentRetrievalService(
                ContentChunkRepositoryImpl(session), self._embedder
            ).search_scenario_content(scenario_id, query, limit)
        return [
            ScenarioContent(
                title=chunk.title, content=chunk.content, distance=chunk.distance
            )
            for chunk in chunks
        ]

    async def search_grammar_reference(
        self, skill_keys: Collection[str]
    ) -> list[GrammarRuleView]:
        async with self._session_factory() as session:
            rules = await GrammarReferenceService(
                ContentChunkRepositoryImpl(session)
            ).get_rules(skill_keys)
        return [
            GrammarRuleView(
                skill_key=rule.skill_key or "", title=rule.title, content=rule.content
            )
            for rule in rules
        ]

    async def get_active_weaknesses(self, user_id: uuid.UUID) -> list[ActiveWeakness]:
        async with self._session_factory() as session:
            records = await WeaknessService(
                WeaknessRecordRepositoryImpl(session),
                LearningSessionRepositoryImpl(session),
            ).get_active_weaknesses(user_id)
        return [
            ActiveWeakness(
                category=record.category,
                skill_key=record.skill_key,
                state=record.state,
                clean_streak=record.clean_streak,
            )
            for record in records
        ]

    async def get_persona_memory(
        self, user_id: uuid.UUID, scenario_id: str
    ) -> PersonaMemoryView | None:
        async with self._session_factory() as session:
            memory = await PersonaService(
                PersonaMemoryRepositoryImpl(session)
            ).get_memory(user_id, scenario_id)
        return None if memory is None else PersonaMemoryView(facts=memory.facts)
