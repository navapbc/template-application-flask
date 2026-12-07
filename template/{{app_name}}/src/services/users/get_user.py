import uuid

from sqlalchemy import orm, select

from src.adapters.db import Session
from src.api.route_utils import raise_flask_error
from src.db.models.user_models import User


# TODO: separate controller and service concerns
# https://github.com/navapbc/template-application-flask/issues/49#issue-1505008251
# TODO: Use classes / objects as inputs to service methods
# https://github.com/navapbc/template-application-flask/issues/52
def get_user(db_session: Session, user_id: uuid.UUID) -> User:
    result = db_session.execute(
        select(User).where(User.id == user_id).options(orm.selectinload(User.link_roles))
    ).scalar_one_or_none()

    if result is None:
        raise_flask_error(404, f"Could not find user with ID {user_id}")

    return result
