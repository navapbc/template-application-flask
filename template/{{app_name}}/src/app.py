import logging

from fastapi import Depends, FastAPI
from fastapi.responses import HTMLResponse

import src.adapters.db as db
import src.adapters.db.fastapi_db as fastapi_db
import src.logging
import src.logging.api_logger as api_logger
from src.api.error_handlers import register_error_handlers
from src.api.healthcheck import healthcheck_router
from src.api.users import user_router
from src.app_config import AppConfig

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    src.logging.init(__package__)

    app_config = AppConfig()

    app = FastAPI(
        title="Template Application Flask",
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
    )

    api_logger.init_app(logging.root, app, app_name=__name__)

    db_client = db.PostgresDBClient()
    fastapi_db.register_db_client(db_client, app)

    register_error_handlers(app)
    register_routers(app)
    register_index(app)

    return app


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
