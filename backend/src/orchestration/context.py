from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from llm.client import LLMClient
from mcp_server.client import AnalysisToolGateway, CadenceToolGateway


@dataclass
class ConversationRuntimeContext:
    briefing_llm: LLMClient
    conversing_llm: LLMClient
    tools: CadenceToolGateway
    session_factory: async_sessionmaker[AsyncSession]


@dataclass
class AnalysisRuntimeContext:
    session_analysis_llm: LLMClient
    tools: AnalysisToolGateway
    session_factory: async_sessionmaker[AsyncSession]
