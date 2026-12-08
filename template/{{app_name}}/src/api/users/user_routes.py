import logging
import uuid
from typing import Any

from fastapi import APIRouter, Security, status

import src.api.users.user_schemas as user_schemas
import src.services.users as user_service
from src.adapters.db.fastapi_db import DbSession
from src.api.error_handlers import ERROR_RESPONSE
from src.api.schemas.response_schema import ApiResponseSchema, PaginatedApiResponseSchema
from src.auth.api_key_auth import verify_api_key
from src.db.models.user_models import User

logger = logging.getLogger(__name__)

# Every route on this router requires authentication
user_router = APIRouter(
    tags=["User"],
    dependencies=[Security(verify_api_key)],
    responses={401: ERROR_RESPONSE, 422: ERROR_RESPONSE},
)


@user_router.post("/v1/users", status_code=status.HTTP_201_CREATED)
def user_post(
    db_session: DbSession, user_params: user_schemas.UserRequestSchema
) -> ApiResponseSchema[user_schemas.UserSchema]:
    user = user_service.create_user(db_session, user_params)
    logger.info("Successfully inserted user", extra=get_user_log_params(user))
    return ApiResponseSchema[user_schemas.UserSchema](
        message="Success", data=user, status_code=status.HTTP_201_CREATED
    )


# PUT is a full replace of the user - all required fields must be
# provided, and any optional fields not provided are cleared.
@user_router.put("/v1/users/{user_id}", responses={404: ERROR_RESPONSE})
def user_put(
    db_session: DbSession, user_id: uuid.UUID, user_params: user_schemas.UserRequestSchema
) -> ApiResponseSchema[user_schemas.UserSchema]:
    user = user_service.update_user(db_session, user_id, user_params)
    logger.info("Successfully updated user", extra=get_user_log_params(user))
    return ApiResponseSchema[user_schemas.UserSchema](message="Success", data=user)


@user_router.get("/v1/users/{user_id}", responses={404: ERROR_RESPONSE})
def user_get(
    db_session: DbSession, user_id: uuid.UUID
) -> ApiResponseSchema[user_schemas.UserSchema]:
    user = user_service.get_user(db_session, user_id)
    logger.info("Successfully fetched user", extra=get_user_log_params(user))
    return ApiResponseSchema[user_schemas.UserSchema](message="Success", data=user)


@user_router.post("/v1/users/search")
def user_search(
    db_session: DbSession, search_params: user_schemas.UserSearchSchema
) -> PaginatedApiResponseSchema[user_schemas.UserSchema]:
    user_result, pagination_info = user_service.search_user(db_session, search_params)
    logger.info("Successfully searched users")
    return PaginatedApiResponseSchema[user_schemas.UserSchema](
        message="Success", data=user_result, pagination_info=pagination_info
    )


def get_user_log_params(user: User) -> dict[str, Any]:
    return {"user.id": user.id}
