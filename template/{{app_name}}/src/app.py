import logging
from collections.abc import AsyncGenerator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

import anyio.to_thread
from fastapi import Depends, FastAPI
from fastapi.responses import HTMLResponse

import src.adapters.db as db
import src.adapters.db.fastapi_db as fastapi_db
import src.logging
import src.logging.api_logger as api_logger
from src.adapters.db.clients.postgres_config import get_db_config
from src.api.error_handlers import register_error_handlers
from src.api.healthcheck import healthcheck_router
from src.api.request_body_limit import RequestBodyLimitMiddleware
from src.api.users import user_router
from src.app_config import AppConfig

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    src.logging.init(__package__)

    app_config = AppConfig()
    db_config = get_db_config()

    app = FastAPI(
        title="Template Application FastAPI",
        description="Template API for a FastAPI Application",
        contact={
            "name": "Nava PBC Engineering",
            "url": "https://www.navapbc.com",
            "email": "engineering@navapbc.com",
        },
        # The interactive API documentation, eg. Swagger
        docs_url="/docs",
        # Adds the matched route to the request's logs, see api_logger
        dependencies=[Depends(api_logger.add_route_to_request_logs)],
        swagger_ui_parameters={
            "persistAuthorization": app_config.persist_authorization_openapi,
        },
        lifespan=build_lifespan(
            thread_pool_size=app_config.api_thread_pool_size or db_config.max_connections
        ),
    )

    # Middleware added later wraps the ones added before it, so this is added
    # before init_app to make sure requests it rejects are still logged.
    app.add_middleware(RequestBodyLimitMiddleware, max_body_size=app_config.max_request_body_size)
    api_logger.init_app(logging.root, app, app_name=__name__)

    db_client = db.PostgresDBClient(db_config)
    fastapi_db.register_db_client(db_client, app)

    register_error_handlers(app)
    register_routers(app)
    register_index(app)

    return app


def build_lifespan(
    thread_pool_size: int,
) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    """
    Build the function that handles startup and shutdown of the app,
    which runs in each worker process.
    See https://fastapi.tiangolo.com/advanced/events/
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        # Startup

        # FastAPI runs sync (`def`) routes and dependencies in this threadpool, so its
        # size is the most of those that can run at once. It is created per event loop,
        # so it can only be configured once the app is running.
        anyio.to_thread.current_default_thread_limiter().total_tokens = thread_pool_size
        logger.info("Configured API thread pool", extra={"thread_pool_size": thread_pool_size})

        try:
            yield
        finally:
            # Shutdown
            fastapi_db.dispose_db_clients(app)
            logger.info("Closed DB connections")

    return lifespan


def register_routers(app: FastAPI) -> None:
    app.include_router(healthcheck_router)
    app.include_router(user_router)


def register_index(app: FastAPI) -> None:
    @app.get("/", include_in_schema=False, response_class=HTMLResponse)
    def index() -> str:
        return """
            <!Doctype html>
            <html lang="en">
                <head><title>Home</title></head>
                <body>
                    <main>
                        <h1>Home</h1>
                        <p>Visit <a href="/docs">/docs</a> to view the api documentation for this project.</p>
                    </main>
                </body>
            </html>
        """
