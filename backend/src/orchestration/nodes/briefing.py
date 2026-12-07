import asyncio
import logging

from langgraph.runtime import Runtime

from mcp_server.exceptions import McpToolError, McpUnavailableError
from mcp_server.schemas import PersonaMemoryView, ScenarioContent
from orchestration.context import ConversationRuntimeContext
from orchestration.prompts import (
    build_persona_system_prompt,
    build_scenario_content_query,
    opening_messages,
)
from orchestration.state import ConversationState
from orchestration.streaming import stream_reply
from scenarios.config import Scenario, get_scenario

SCENARIO_CONTENT_LIMIT = 10
SCENARIO_CONTENT_TIMEOUT_SECONDS = 5

logger = logging.getLogger(__name__)


async def _search_scenario_content(
    runtime: Runtime[ConversationRuntimeContext],
    scenario: Scenario,
    persona_memory: PersonaMemoryView | None,
) -> list[ScenarioContent]:
    async with asyncio.timeout(SCENARIO_CONTENT_TIMEOUT_SECONDS):
        return await runtime.context.tools.search_scenario_content(
            scenario.id,
            build_scenario_content_query(scenario, persona_memory),
            SCENARIO_CONTENT_LIMIT,
        )


async def _retrieve_reference_content(
    runtime: Runtime[ConversationRuntimeContext],
    scenario: Scenario,
    persona_memory: PersonaMemoryView | None,
) -> list[ScenarioContent]:
    try:
        return await _search_scenario_content(runtime, scenario, persona_memory)
    except (McpUnavailableError, McpToolError, TimeoutError):
        logger.warning(
            "Scenario content unavailable; briefing %s without it",
            scenario.id,
            exc_info=True,
        )
        return []


async def briefing_node(
    state: ConversationState, *, runtime: Runtime[ConversationRuntimeContext]
) -> dict[str, object]:
    scenario = get_scenario(state["scenario_id"])
    persona_memory = await runtime.context.tools.get_persona_memory(
        state["user_id"], state["scenario_id"]
    )
    reference_content = await _retrieve_reference_content(
        runtime, scenario, persona_memory
    )

    system_prompt = build_persona_system_prompt(
        scenario, persona_memory, reference_content
    )
    opening_line = await stream_reply(
        runtime.context.briefing_llm,
        system_prompt,
        opening_messages(),
        runtime.stream_writer,
    )
    return {
        "system_prompt": system_prompt,
        "transcript": [{"role": "assistant", "content": opening_line}],
    }
