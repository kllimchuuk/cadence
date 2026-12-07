import hmac
import logging
import uuid
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.context import Context
from pydantic import Field
from starlette.applications import Starlette
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from mcp_server.caller_token import CallerTokens
from mcp_server.schemas import (
    MAX_SKILL_KEYS,
    ActiveWeakness,
    GrammarRuleView,
    PersonaMemoryView,
    ScenarioContent,
)
from mcp_server.tools import CadenceTools
from weaknesses.skill_keys import GrammarSkillKey

CALLER_HEADER = "x-caller-token"
MAX_CONTENT_LIMIT = 20

logger = logging.getLogger(__name__)

SkillKeys = Annotated[
    list[GrammarSkillKey], Field(min_length=1, max_length=MAX_SKILL_KEYS)
]
ContentLimit = Annotated[int, Field(ge=1, le=MAX_CONTENT_LIMIT)]


class ServiceTokenMiddleware:
    def __init__(self, app: ASGIApp, token: str) -> None:
        self._app = app
        self._expected = f"Bearer {token}"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            supplied = Headers(scope=scope).get("authorization", "")
            if not hmac.compare_digest(supplied, self._expected):
                await JSONResponse({"error": "unauthorized"}, status_code=401)(
                    scope, receive, send
                )
                return
        await self._app(scope, receive, send)


def caller_of(ctx: Context, caller_tokens: CallerTokens) -> uuid.UUID:
    return caller_tokens.verify((ctx.headers or {}).get(CALLER_HEADER, ""))


def log_call(tool: str, user_id: uuid.UUID | None, **arguments: object) -> None:
    logger.info("mcp tool=%s user=%s arguments=%s", tool, user_id, arguments)


def register_scenario_search(server: MCPServer, tools: CadenceTools) -> None:
    @server.tool(
        description=(
            "Find realistic questions and phrases for one practice scenario, most "
            "relevant to the query first. Use it to ground a role-play persona. "
            "scenario_id is the scenario id such as job_interview."
        )
    )
    async def search_scenario_content(
        scenario_id: str, query: str, limit: ContentLimit = 10
    ) -> list[ScenarioContent]:
        log_call(
            "search_scenario_content",
            None,
            scenario_id=scenario_id,
            query_chars=len(query),
            limit=limit,
        )
        return await tools.search_scenario_content(scenario_id, query, limit)


def register_grammar_reference(server: MCPServer, tools: CadenceTools) -> None:
    @server.tool(
        description=(
            "Get the grammar reference rules for the given skill keys, to explain "
            "an error or a correct use from a real reference. Only keys from the "
            "closed skill vocabulary are accepted; request a key only when the "
            "learner's own words show it."
        )
    )
    async def search_grammar_reference(
        skill_keys: SkillKeys,
    ) -> list[GrammarRuleView]:
        keys = [key.value for key in skill_keys]
        log_call("search_grammar_reference", None, skill_keys=keys)
        return await tools.search_grammar_reference(keys)


def register_active_weaknesses(
    server: MCPServer, tools: CadenceTools, caller_tokens: CallerTokens
) -> None:
    @server.tool(
        description=(
            "List the grammar skills currently tracked for the calling learner "
            "(state active or probation) with their clean-use streaks. Takes no "
            "arguments: the learner is identified by the connection."
        )
    )
    async def get_active_weaknesses(ctx: Context) -> list[ActiveWeakness]:
        user_id = caller_of(ctx, caller_tokens)
        log_call("get_active_weaknesses", user_id)
        return await tools.get_active_weaknesses(user_id)


def register_persona_memory(
    server: MCPServer, tools: CadenceTools, caller_tokens: CallerTokens
) -> None:
    @server.tool(
        description=(
            "Get the facts the persona remembers about the calling learner for one "
            "scenario, or null when nothing is remembered yet. The learner is "
            "identified by the connection."
        )
    )
    async def get_persona_memory(
        scenario_id: str, ctx: Context
    ) -> PersonaMemoryView | None:
        user_id = caller_of(ctx, caller_tokens)
        log_call("get_persona_memory", user_id, scenario_id=scenario_id)
        return await tools.get_persona_memory(user_id, scenario_id)


def build_mcp_server(tools: CadenceTools, caller_tokens: CallerTokens) -> MCPServer:
    server = MCPServer("cadence")
    register_scenario_search(server, tools)
    register_grammar_reference(server, tools)
    register_active_weaknesses(server, tools, caller_tokens)
    register_persona_memory(server, tools, caller_tokens)
    return server


def build_mcp_app(
    tools: CadenceTools, service_token: str, caller_tokens: CallerTokens
) -> Starlette:
    app = build_mcp_server(tools, caller_tokens).streamable_http_app()
    app.add_middleware(ServiceTokenMiddleware, token=service_token)
    return app
