import asyncio
import uuid

import pytest
from alembic import command
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from core.database import (
    build_engine,
    build_session_factory,
    engine_disposed_on_exit,
    psycopg_dsn,
)
from mcp_server.tools import CadenceTools
from orchestration.context import ConversationRuntimeContext
from orchestration.graph import RECURSION_LIMIT_PER_TURN, build_conversation_graph
from orchestration.nodes.conversing import MAX_CONVERSATION_TURNS
from orchestration.state import initial_conversation_state
from practice.models import SessionStatus
from practice.repository import LearningSessionRepositoryImpl
from users.repository import UserRepositoryImpl

from tests.fakes import FakeEmbeddingClient, FakeLLMClient
from tests.helpers import alembic_config, run_graph_to_completion


async def _seed(session_factory):
    async with session_factory() as setup_session:
        user = await UserRepositoryImpl(setup_session).create(
            email="learner@cadence.test",
            first_name="Learner",
            last_name="One",
            nickname="learner",
            hashed_password="hashed",
        )
        learning_session = await LearningSessionRepositoryImpl(setup_session).create(
            user.id, "job_interview"
        )
        await setup_session.commit()
    return user, learning_session


async def _converse_to_the_end(dsn, session_factory, user, learning_session, thread_id):
    context = ConversationRuntimeContext(
        briefing_llm=FakeLLMClient("Hi, thanks for joining!"),
        conversing_llm=FakeLLMClient("That's a great start — tell me more."),
        tools=CadenceTools(session_factory, FakeEmbeddingClient()),
        session_factory=session_factory,
    )
    initial_state = initial_conversation_state(
        learning_session.id, user.id, "job_interview"
    )
    async with AsyncPostgresSaver.from_conn_string(dsn) as checkpointer:
        await checkpointer.setup()
        graph = build_conversation_graph(checkpointer=checkpointer)
        return await run_graph_to_completion(
            graph,
            initial_state,
            context,
            config={
                "configurable": {"thread_id": thread_id},
                "recursion_limit": RECURSION_LIMIT_PER_TURN,
            },
            user_turns=["Sounds good." for _ in range(MAX_CONVERSATION_TURNS)],
        )


async def _read_snapshot(dsn, thread_id):
    async with AsyncPostgresSaver.from_conn_string(dsn) as restarted_checkpointer:
        restarted_graph = build_conversation_graph(checkpointer=restarted_checkpointer)
        return await restarted_graph.aget_state(
            {"configurable": {"thread_id": thread_id}}
        )


async def _read_finished(session_factory, user, learning_session):
    async with session_factory() as verify_session:
        return await LearningSessionRepositoryImpl(verify_session).get_by_id(
            learning_session.id, user.id
        )


async def _converse_and_reload(dsn, session_factory, user, learning_session, thread_id):
    invoked_result = await _converse_to_the_end(
        dsn, session_factory, user, learning_session, thread_id
    )
    snapshot = await _read_snapshot(dsn, thread_id)
    finished = await _read_finished(session_factory, user, learning_session)
    return invoked_result, snapshot, finished


async def _remove_user(session_factory, user_id):
    async with session_factory() as cleanup_session:
        user_repository = UserRepositoryImpl(cleanup_session)
        stored_user = await user_repository.get_by_id(user_id)
        if stored_user is not None:
            await user_repository.delete(stored_user)
        await cleanup_session.commit()


@pytest.mark.asyncio
async def test_a_finished_session_is_readable_from_a_fresh_checkpointer(
    throwaway_database: str,
) -> None:
    await asyncio.to_thread(command.upgrade, alembic_config(throwaway_database), "head")

    dsn = psycopg_dsn(throwaway_database)
    thread_id = str(uuid.uuid4())

    engine = build_engine(throwaway_database)
    async with engine_disposed_on_exit(engine):
        session_factory = build_session_factory(engine)
        user, learning_session = await _seed(session_factory)
        try:
            invoked_result, snapshot, finished = await _converse_and_reload(
                dsn, session_factory, user, learning_session, thread_id
            )
        finally:
            await _remove_user(session_factory, user.id)

    assert snapshot.values["transcript"] == invoked_result["transcript"]
    assert snapshot.values["turn_count"] == invoked_result["turn_count"]
    assert snapshot.values["should_exit"] is True

    assert finished is not None
    assert finished.status == SessionStatus.COMPLETED
    assert finished.transcript == invoked_result["transcript"]
