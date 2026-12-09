import logging
import uuid
from typing import Any

import src.adapters.db as db
import src.adapters.db.flask_db as flask_db
import src.api.response as response
import src.api.users.user_schemas as user_schemas
import src.services.users as user_service
from src.api.schemas.response_schema import ApiResponseSchema, PaginatedApiResponseSchema
from src.api.users.user_blueprint import user_blueprint
from src.auth.api_key_auth import api_key_auth
from src.db.models.user_models import User

logger = logging.getLogger(__name__)


@user_blueprint.post("/v1/users")
@user_blueprint.input(user_schemas.UserRequestSchema, arg_name="user_params")
@user_blueprint.output(ApiResponseSchema[user_schemas.UserSchema], status_code=201)
@user_blueprint.auth_required(api_key_auth)
@flask_db.with_db_session()
def user_post(
    db_session: db.Session, user_params: user_schemas.UserRequestSchema
) -> response.ApiResponse:
    """
    POST /v1/users
    """
    user = user_service.create_user(db_session, user_params)
    logger.info("Successfully inserted user", extra=get_user_log_params(user))
    return response.ApiResponse(message="Success", data=user)


@user_blueprint.put("/v1/users/<uuid:user_id>")
# PUT is a full replace of the user - all required fields must be
# provided, and any optional fields not provided are cleared.
@user_blueprint.input(user_schemas.UserRequestSchema, arg_name="user_params")
@user_blueprint.output(ApiResponseSchema[user_schemas.UserSchema])
@user_blueprint.auth_required(api_key_auth)
@flask_db.with_db_session()
def user_put(
    db_session: db.Session, user_id: uuid.UUID, user_params: user_schemas.UserRequestSchema
) -> response.ApiResponse:
    user = user_service.update_user(db_session, user_id, user_params)
    logger.info("Successfully updated user", extra=get_user_log_params(user))
    return response.ApiResponse(message="Success", data=user)


@user_blueprint.get("/v1/users/<uuid:user_id>")
@user_blueprint.output(ApiResponseSchema[user_schemas.UserSchema])
@user_blueprint.auth_required(api_key_auth)
@flask_db.with_db_session()
def user_get(db_session: db.Session, user_id: uuid.UUID) -> response.ApiResponse:
    user = user_service.get_user(db_session, user_id)
    logger.info("Successfully fetched user", extra=get_user_log_params(user))
    return response.ApiResponse(message="Success", data=user)


@user_blueprint.post("/v1/users/search")
@user_blueprint.input(user_schemas.UserSearchSchema, arg_name="search_params")
@user_blueprint.output(PaginatedApiResponseSchema[user_schemas.UserSchema])
@user_blueprint.auth_required(api_key_auth)
@flask_db.with_db_session()
def user_search(
    db_session: db.Session, search_params: user_schemas.UserSearchSchema
) -> response.ApiResponse:
    user_result, pagination_info = user_service.search_user(db_session, search_params)
    logger.info("Successfully searched users")
    return response.ApiResponse(
        message="Success", data=user_result, pagination_info=pagination_info
    )


def get_user_log_params(user: User) -> dict[str, Any]:
    return {"user.id": user.id}
