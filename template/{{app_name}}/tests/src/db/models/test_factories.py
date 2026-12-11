from datetime import date, datetime

import pytest

import src.adapters.db as db
from src.constants.lookup_constants import RoleType
from src.db.models.user_models import User
from tests.src.db.models.factories import RoleFactory, UserFactory

user_params = {
    "first_name": "Alvin",
    "middle_name": "Bob",
    "last_name": "Chester",
    "phone_number": "999-999-9999",
    "date_of_birth": date(2022, 1, 1),
    "is_active": False,
    "roles": [RoleType.ADMIN],
}


def validate_user_record(user: User, user_expected_values=None):
    if user_expected_values:
        assert user.id is not None
        for k, v in user_expected_values.items():
            user_v = getattr(user, k)
            if k == "roles":
                assert set(user_v) == set(v)
            else:
                if isinstance(user_v, datetime):
                    user_v = user_v.isoformat()

                assert str(user_v) == str(v)

    else:
        # Otherwise just validate the values are set
        assert user.id is not None
        assert user.first_name is not None
        assert user.last_name is not None
        assert user.phone_number is not None
        assert user.date_of_birth is not None
        assert user.is_active is not None
        assert user.roles is not None


def test_user_factory_build():
    # Build doesn't use the DB

    # Build sets the values
    user = UserFactory.build()
    validate_user_record(user)

    user = UserFactory.build(**user_params)
    validate_user_record(user, user_params)


def test_factory_create_uninitialized_db_session():
    # DB factory access is disabled from tests unless you add the
    # 'enable_factory_create' fixture.
    with pytest.raises(Exception, match="No DB session set for factories"):
        UserFactory.create()


def test_user_factory_create(enable_factory_create, db_session: db.Session):
    # Create actually writes a record to the DB when run
    # so we'll check the DB directly as well.
    user = UserFactory.create()
    validate_user_record(user)

    # Make certain the DB record matches the factory one. The user is removed from the
    # session first, otherwise the query returns the same in-memory object.
    db_session.expunge(user)
    db_record = db_session.query(User).filter(User.id == user.id).one_or_none()
    assert db_record is not user
    validate_user_record(db_record, user.for_json() | {"roles": user.roles})

    user = UserFactory.create(**user_params)
    validate_user_record(user, user_params)

    db_session.expunge(user)
    db_record = db_session.query(User).filter(User.id == user.id).one_or_none()
    validate_user_record(db_record, user_params)

    # Make certain nullable fields can be overriden
    null_params = {"middle_name": None}
    user = UserFactory.create(**null_params)
    validate_user_record(user, null_params)


def test_role_factory_create(enable_factory_create):
    # Verify if you build a Role directly, it gets
    # a user attached to it with that single role
    role = RoleFactory.create()
    assert role.user is not None
    assert len(role.user.roles) == 1
