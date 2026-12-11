from fastapi import APIRouter
from sqlalchemy import text

from src.adapters.db.fastapi_db import DbSession
from src.api.schemas.response_schema import ApiResponseSchema

healthcheck_router = APIRouter(tags=["Health"])


@healthcheck_router.get("/health")
def health(db_session: DbSession) -> ApiResponseSchema[None]:
    # If the DB can't be reached, the query raises and the request fails with a 500
    with db_session.begin():
        db_session.scalar(text("SELECT 1 AS healthy"))

    return ApiResponseSchema[None](message="Service healthy", data=None)
