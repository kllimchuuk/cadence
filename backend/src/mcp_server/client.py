import uuid
from collections.abc import Collection
from typing import Protocol

import httpx2
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError

from mcp_server.exceptions import McpToolError, McpUnavailableError
from mcp_server.schemas import (
    ActiveWeakness,
    GrammarRuleView,
    PersonaMemoryView,
    ScenarioContent,
)
from mcp_server.server import CALLER_HEADER


class CadenceToolGateway(Protocol):
    async def search_scenario_content(
        self, scenario_id: str, query: str, limit: int
    ) -> list[ScenarioContent]: ...

    async def search_grammar_reference(
        self, skill_keys: Collection[str]
    ) -> list[GrammarRuleView]: ...

    async def get_active_weaknesses(
        self, user_id: uuid.UUID
    ) -> list[ActiveWeakness]: ...

    async def get_persona_memory(
        self, user_id: uuid.UUID, scenario_id: str
    ) -> PersonaMemoryView | None: ...


class McpToolClient:
    def __init__(self, url: str, service_token: str) -> None:
        self._url = url
        self._service_token = service_token

    async def search_scenario_content(
        self, scenario_id: str, query: str, limit: int
    ) -> list[ScenarioContent]:
        result = await self._call(
            "search_scenario_content",
            {"scenario_id": scenario_id, "query": query, "limit": limit},
        )
        return [ScenarioContent.model_validate(item) for item in result]

    async def search_grammar_reference(
        self, skill_keys: Collection[str]
    ) -> list[GrammarRuleView]:
        result = await self._call(
            "search_grammar_reference", {"skill_keys": list(skill_keys)}
        )
        return [GrammarRuleView.model_validate(item) for item in result]

    async def get_active_weaknesses(self, user_id: uuid.UUID) -> list[ActiveWeakness]:
        result = await self._call("get_active_weaknesses", {}, user_id)
        return [ActiveWeakness.model_validate(item) for item in result]

    async def get_persona_memory(
        self, user_id: uuid.UUID, scenario_id: str
    ) -> PersonaMemoryView | None:
        result = await self._call(
            "get_persona_memory", {"scenario_id": scenario_id}, user_id
        )
        return None if result is None else PersonaMemoryView.model_validate(result)

    async def _call(
        self,
        tool: str,
        arguments: dict[str, object],
        user_id: uuid.UUID | None = None,
    ) -> object:
        headers = {"authorization": f"Bearer {self._service_token}"}
        if user_id is not None:
            headers[CALLER_HEADER] = str(user_id)
        try:
            async with httpx2.AsyncClient(headers=headers) as http:
                async with Client(
                    streamable_http_client(self._url, http_client=http)
                ) as client:
                    result = await client.call_tool(tool, arguments)
        except (httpx2.HTTPError, MCPError, OSError, ExceptionGroup) as error:
            raise McpUnavailableError() from error
        if result.is_error:
            raise McpToolError(tool)
        return (result.structured_content or {}).get("result")
