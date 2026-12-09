import logging

from fastapi import APIRouter, Response
from sqlalchemy import text

from src.adapters.db.fastapi_db import DbSession
from src.api.route_utils import raise_api_error
from src.api.schemas.response_schema import ApiResponseSchema

logger = logging.getLogger(__name__)


healthcheck_router = APIRouter(tags=["Health"])


@healthcheck_router.get("/health", responses={503: {"model": ApiResponseSchema[None]}})
def health(db_session: DbSession, response: Response) -> ApiResponseSchema[None]:
    try:
        with db_session.begin():
            if db_session.scalar(text("SELECT 1 AS healthy")) != 1:
                raise_api_error(500, "Healthcheck failed")
        return ApiResponseSchema[None](message="Service healthy", data=None)
    except Exception:
        logger.exception("Connection to DB failure")
        response.status_code = 503
        return ApiResponseSchema[None](message="Service unavailable", data=None, status_code=503)
