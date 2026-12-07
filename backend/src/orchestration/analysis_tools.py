import logging
import uuid
from typing import Any

from llm.client import ToolCall
from mcp_server.client import AnalysisToolGateway
from mcp_server.exceptions import McpToolError
from mcp_server.schemas import MAX_SKILL_KEYS, ActiveWeakness, GrammarRuleView

WEAKNESSES_TOOL = "get_active_weaknesses"
GRAMMAR_TOOL = "search_grammar_reference"
ANALYSIS_TOOL_NAMES = (WEAKNESSES_TOOL, GRAMMAR_TOOL)

logger = logging.getLogger(__name__)


class AnalysisToolRun:
    def __init__(self, gateway: AnalysisToolGateway, user_id: uuid.UUID) -> None:
        self._gateway = gateway
        self._user_id = user_id
        self._weaknesses: list[ActiveWeakness] | None = None
        self._rules: dict[str, GrammarRuleView] = {}

    async def execute(self, call: ToolCall) -> dict[str, Any]:
        if call.name not in ANALYSIS_TOOL_NAMES:
            return self._refuse(call)
        logger.info(
            "analysis tool call name=%s arguments=%s", call.name, call.arguments
        )
        return await self._run_tool(call)

    @staticmethod
    def _refuse(call: ToolCall) -> dict[str, Any]:
        logger.info("analysis tool call refused name=%s", call.name)
        return {
            "error": f"Unknown tool {call.name}. "
            f"Use one of: {', '.join(ANALYSIS_TOOL_NAMES)}."
        }

    async def _run_tool(self, call: ToolCall) -> dict[str, Any]:
        try:
            result = await self._gateway.call_tool(
                call.name, call.arguments, self._user_id
            )
        except McpToolError as error:
            return {"error": error.message}
        self._remember(call.name, result)
        return {"result": result}

    async def complete(self) -> tuple[list[ActiveWeakness], list[GrammarRuleView]]:
        if self._weaknesses is None:
            self._weaknesses = await self._gateway.get_active_weaknesses(self._user_id)
        missing = sorted(
            {weakness.skill_key for weakness in self._weaknesses} - set(self._rules)
        )
        for start in range(0, len(missing), MAX_SKILL_KEYS):
            batch = missing[start : start + MAX_SKILL_KEYS]
            for rule in await self._gateway.search_grammar_reference(batch):
                self._rules[rule.skill_key] = rule
        return self._weaknesses, [self._rules[key] for key in sorted(self._rules)]

    def _remember(self, name: str, result: object) -> None:
        if name == WEAKNESSES_TOOL:
            self._weaknesses = [ActiveWeakness.model_validate(item) for item in result]
            return
        for item in result:
            rule = GrammarRuleView.model_validate(item)
            self._rules[rule.skill_key] = rule
