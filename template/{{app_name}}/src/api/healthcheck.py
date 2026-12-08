import logging

from apiflask import APIBlueprint
from sqlalchemy import text
from werkzeug.exceptions import ServiceUnavailable

import src.adapters.db as db
import src.adapters.db.flask_db as flask_db
from src.api import response
from src.api.route_utils import raise_flask_error
from src.api.schemas.response_schema import ApiResponseSchema

logger = logging.getLogger(__name__)


healthcheck_blueprint = APIBlueprint("healthcheck", __name__, tag="Health")


@healthcheck_blueprint.get("/health")
@healthcheck_blueprint.output(ApiResponseSchema[None])
@healthcheck_blueprint.doc(responses=[200, ServiceUnavailable.code])
@flask_db.with_db_session()
def health(db_session: db.Session) -> tuple[response.ApiResponse, int]:
    try:
        with db_session.begin():
            if db_session.scalar(text("SELECT 1 AS healthy")) != 1:
                raise_flask_error(500, "Healthcheck failed")
        return response.ApiResponse(message="Service healthy"), 200
    except Exception:
        logger.exception("Connection to DB failure")
        return response.ApiResponse(message="Service unavailable"), ServiceUnavailable.code
