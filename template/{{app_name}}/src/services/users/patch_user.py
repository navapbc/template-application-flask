import uuid
from datetime import date
from typing import TypedDict

from src.adapters.db import Session
from src.constants.lookup_constants import RoleType
from src.db.models.user_models import User
from src.services.users.get_user import get_user


class PatchUserParams(TypedDict, total=False):
    first_name: str
    middle_name: str
    last_name: str
    phone_number: str
    date_of_birth: date
    is_active: bool
    roles: list[RoleType]


# TODO: separate controller and service concerns
# https://github.com/navapbc/template-application-flask/issues/49#issue-1505008251
# TODO: Use classes / objects as inputs to service methods
# https://github.com/navapbc/template-application-flask/issues/52
def patch_user(
    db_session: Session,
    user_id: uuid.UUID,
    patch_user_params: PatchUserParams,
) -> User:
    with db_session.begin():
        user = get_user(db_session, user_id)

        for key, value in patch_user_params.items():
            setattr(user, key, value)

    return user
