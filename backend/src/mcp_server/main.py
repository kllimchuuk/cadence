import uvicorn
from starlette.applications import Starlette

from config import Settings, settings
from core.database import build_engine, build_session_factory
from llm.factory import LLMClientFactory
from mcp_server.caller_token import CALLER_TOKEN_MAX_AGE_SECONDS, CallerTokens
from mcp_server.server import build_mcp_app
from mcp_server.tools import CadenceTools


def create_app(app_settings: Settings) -> Starlette:
    session_factory = build_session_factory(build_engine(app_settings.DATABASE_URL))
    embedder = LLMClientFactory(
        app_settings.GEMINI_API_KEY, app_settings.LLM_TIMEOUT_SECONDS
    ).create_embedding_client(app_settings.GEMINI_EMBEDDING_MODEL)
    return build_mcp_app(
        CadenceTools(session_factory, embedder),
        app_settings.MCP_SERVICE_TOKEN,
        CallerTokens(app_settings.SECRET_KEY, CALLER_TOKEN_MAX_AGE_SECONDS),
    )


if __name__ == "__main__":
    uvicorn.run(
        create_app(settings),
        host=settings.MCP_SERVER_HOST,
        port=settings.MCP_SERVER_PORT,
    )
