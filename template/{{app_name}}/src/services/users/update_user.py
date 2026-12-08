import uuid

from src.adapters.db import Session
from src.api.users.user_schemas import UserRequestSchema
from src.db.models.user_models import User
from src.services.users.get_user import get_user


def update_user(
    db_session: Session,
    user_id: uuid.UUID,
    user_params: UserRequestSchema,
) -> User:
    """
    Fully replace a user's values with those provided.

    Any optional field that is not set in user_params will be set to its
    default (eg. None), so callers must always send the complete user.
    """
    with db_session.begin():
        user = get_user(db_session, user_id)

        for key, value in user_params.model_dump().items():
            setattr(user, key, value)

    return user
