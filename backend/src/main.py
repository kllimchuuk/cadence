import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg_pool import AsyncConnectionPool
from starlette.middleware.sessions import SessionMiddleware

from auth.oauth import build_google_oauth
from auth.router import router as auth_router
from config import Settings, settings
from core.database import (
    build_engine,
    build_session_factory,
    engine_disposed_on_exit,
    psycopg_dsn,
)
from core.exceptions import AppException
from llm.factory import LLMClientFactory
from orchestration.checkpointer import prepare_checkpointer
from orchestration.graph import build_analysis_graph, build_conversation_graph
from practice.router import router as practice_router
from progress.router import router as progress_router
from rag.repository import ContentChunkRepositoryImpl
from rag.service import ContentCorpusService
from realtime.router import router as realtime_router
from scenarios.router import router as scenarios_router
from weaknesses.router import router as weaknesses_router

logger = logging.getLogger(__name__)


async def warn_if_corpus_is_empty(app: FastAPI) -> None:
    embedding_model = app.state.settings.GEMINI_EMBEDDING_MODEL
    async with app.state.session_factory() as session:
        corpus = ContentCorpusService(ContentChunkRepositoryImpl(session))
        if await corpus.is_empty_for(embedding_model):
            logger.warning(
                "The content corpus has nothing embedded with %s, so scenario "
                "grounding is off; run the ingestion command",
                embedding_model,
            )


@asynccontextmanager
async def graphs_ready(app: FastAPI) -> AsyncIterator[None]:
    app_settings = app.state.settings
    async with AsyncConnectionPool(
        conninfo=psycopg_dsn(app_settings.DATABASE_URL),
        max_size=app_settings.CHECKPOINTER_POOL_MAX_SIZE,
        open=False,
        kwargs={"autocommit": True},
    ) as pool:
        checkpointer = await prepare_checkpointer(pool)
        app.state.conversation_graph = build_conversation_graph(
            checkpointer=checkpointer
        )
        app.state.analysis_graph = build_analysis_graph()
        await warn_if_corpus_is_empty(app)
        yield


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with engine_disposed_on_exit(app.state.db_engine):
        async with graphs_ready(app):
            yield


async def domain_exception_handler(
    _request: Request, exc: AppException
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code,
            "message": exc.message,
            "payload": exc.payload,
        },
    )


async def unhandled_exception_handler(
    _request: Request, exc: Exception
) -> JSONResponse:
    logger.exception("Unhandled error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={
            "code": "internal_error",
            "message": "Internal server error",
            "payload": {},
        },
    )


def create_app(app_settings: Settings | None = None) -> FastAPI:
    app_settings = app_settings or settings

    app = FastAPI(lifespan=lifespan)
    app.state.settings = app_settings
    app.state.db_engine = build_engine(app_settings.DATABASE_URL)
    app.state.session_factory = build_session_factory(app.state.db_engine)
    app.state.oauth = build_google_oauth(app_settings)
    app.state.llm_client_factory = LLMClientFactory(
        app_settings.GEMINI_API_KEY, app_settings.LLM_TIMEOUT_SECONDS
    )

    app.add_exception_handler(AppException, domain_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(
        SessionMiddleware,
        secret_key=app_settings.SECRET_KEY,
        session_cookie="oauth_state",
        max_age=600,
        https_only=app_settings.SECURE_COOKIES,
    )

    app.include_router(auth_router)
    app.include_router(realtime_router)
    app.include_router(scenarios_router)
    app.include_router(practice_router)
    app.include_router(weaknesses_router)
    app.include_router(progress_router)

    return app


app = create_app()

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=True,
    )
