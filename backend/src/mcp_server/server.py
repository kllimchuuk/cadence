import hmac
import uuid

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.context import Context
from starlette.applications import Starlette
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from mcp_server.exceptions import MissingCallerError
from mcp_server.schemas import (
    ActiveWeakness,
    GrammarRuleView,
    PersonaMemoryView,
    ScenarioContent,
)
from mcp_server.tools import CadenceTools

CALLER_HEADER = "x-user-id"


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


def caller_of(ctx: Context) -> uuid.UUID:
    try:
        return uuid.UUID((ctx.headers or {}).get(CALLER_HEADER, ""))
    except ValueError:
        raise MissingCallerError()


def build_mcp_server(tools: CadenceTools) -> MCPServer:
    server = MCPServer("cadence")

    @server.tool()
    async def search_scenario_content(
        scenario_id: str, query: str, limit: int = 10
    ) -> list[ScenarioContent]:
        return await tools.search_scenario_content(scenario_id, query, limit)

    @server.tool()
    async def search_grammar_reference(skill_keys: list[str]) -> list[GrammarRuleView]:
        return await tools.search_grammar_reference(skill_keys)

    @server.tool()
    async def get_active_weaknesses(ctx: Context) -> list[ActiveWeakness]:
        return await tools.get_active_weaknesses(caller_of(ctx))

    @server.tool()
    async def get_persona_memory(
        scenario_id: str, ctx: Context
    ) -> PersonaMemoryView | None:
        return await tools.get_persona_memory(caller_of(ctx), scenario_id)

    return server


def build_mcp_app(tools: CadenceTools, service_token: str) -> Starlette:
    app = build_mcp_server(tools).streamable_http_app()
    app.add_middleware(ServiceTokenMiddleware, token=service_token)
    return app
