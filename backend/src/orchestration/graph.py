from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import RetryPolicy

from llm.exceptions import LLMResponseError, LLMUnavailableError
from mcp_server.exceptions import McpUnavailableError
from orchestration.context import AnalysisRuntimeContext, ConversationRuntimeContext
from orchestration.nodes.briefing import briefing_node
from orchestration.nodes.conversing import conversing_node
from orchestration.nodes.finish_session import finish_session_node
from orchestration.nodes.persona_memory_update import persona_memory_update_node
from orchestration.nodes.progress_update import progress_update_node
from orchestration.nodes.session_analysis import session_analysis_node
from orchestration.nodes.weakness_state_update import weakness_state_update_node
from orchestration.nodes.wrap_up import wrap_up_node
from orchestration.state import AnalysisState, ConversationState

_LLM_RETRY_POLICY = RetryPolicy(
    retry_on=(LLMResponseError, LLMUnavailableError, McpUnavailableError),
    max_attempts=3,
)

_MAX_NODES_PER_TURN = 3
_RECURSION_LIMIT_MARGIN = 3
RECURSION_LIMIT_PER_TURN = _MAX_NODES_PER_TURN + _RECURSION_LIMIT_MARGIN


def decide_exit(state: ConversationState) -> str:
    return "exit" if state["should_exit"] else "continue"


def build_conversation_graph(
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    graph = StateGraph(ConversationState, context_schema=ConversationRuntimeContext)
    graph.add_node("briefing", briefing_node, retry_policy=_LLM_RETRY_POLICY)
    graph.add_node("conversing", conversing_node, retry_policy=_LLM_RETRY_POLICY)
    graph.add_node("wrap_up", wrap_up_node)
    graph.add_node("finish_session", finish_session_node)

    graph.add_edge(START, "briefing")
    graph.add_edge("briefing", "conversing")
    graph.add_conditional_edges(
        "conversing", decide_exit, {"continue": "conversing", "exit": "wrap_up"}
    )
    graph.add_edge("wrap_up", "finish_session")
    graph.add_edge("finish_session", END)

    return graph.compile(checkpointer=checkpointer)


def build_analysis_graph() -> CompiledStateGraph:
    graph = StateGraph(AnalysisState, context_schema=AnalysisRuntimeContext)
    graph.add_node(
        "session_analysis", session_analysis_node, retry_policy=_LLM_RETRY_POLICY
    )
    graph.add_node("weakness_state_update", weakness_state_update_node)
    graph.add_node("persona_memory_update", persona_memory_update_node)
    graph.add_node("progress_update", progress_update_node)

    graph.add_edge(START, "session_analysis")
    graph.add_edge("session_analysis", "weakness_state_update")
    graph.add_edge("weakness_state_update", "persona_memory_update")
    graph.add_edge("persona_memory_update", "progress_update")
    graph.add_edge("progress_update", END)

    return graph.compile()
