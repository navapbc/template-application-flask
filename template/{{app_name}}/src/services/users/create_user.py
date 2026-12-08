from src.adapters.db import Session
from src.api.users.user_schemas import UserRequestSchema
from src.db.models.user_models import User
from src.services.users.get_user import get_user


# TODO: separate controller and service concerns
# https://github.com/navapbc/template-application-flask/issues/49#issue-1505008251
def create_user(db_session: Session, user_params: UserRequestSchema) -> User:
    with db_session.begin():
        user = User(
            first_name=user_params.first_name,
            middle_name=user_params.middle_name,
            last_name=user_params.last_name,
            phone_number=user_params.phone_number,
            date_of_birth=user_params.date_of_birth,
            is_active=user_params.is_active,
            roles=user_params.roles,
        )
        db_session.add(user)

    # call get_user for the return to fetch any DB generated values back
    # and handle loading the role relationship
    return get_user(db_session, user.id)
