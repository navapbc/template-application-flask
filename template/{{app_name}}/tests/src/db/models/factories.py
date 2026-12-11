"""Factories for generating test data.

These factories are used to generate test data for the tests. They are
used both for generating in memory objects and for generating objects
that are persisted to the database.

The factories are based on the `factory_boy` library. See
https://factoryboy.readthedocs.io/en/latest/ for more information.
"""

import contextlib
import random
from collections.abc import Generator

import factory
import faker
from factory.enums import CREATE_STRATEGY

import src.adapters.db as db
import src.db.models.user_models as user_models
import src.util.datetime_util as datetime_util
from src.constants.lookup_constants import RoleType
from tests.src.db_test_models import db_test_models

# Only set by the pytest fixture `enable_factory_create`, so that
# tests do not unintentionally write to the database.
_db_session: db.Session | None = None

fake = faker.Faker()

# How many .create()/.create_batch() calls are currently in progress. Only the
# outermost call (depth 1) commits, see BaseFactory._commit_when_done
_create_depth = 0


class Generators:
    Now = factory.LazyFunction(datetime_util.utcnow)
    UtcNow = factory.LazyFunction(datetime_util.utcnow)
    UuidObj = factory.Faker("uuid4", cast_to=None)


class BaseFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        abstract = True
        sqlalchemy_session = None
        # Don't flush/commit per row, _commit_when_done commits everything at the end
        sqlalchemy_session_persistence = None

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        cls._meta.sqlalchemy_session = _db_session
        if _db_session is None:
            raise RuntimeError(
                "No DB session set for factories, use the enable_factory_create fixture "
                "or use .build() instead of .create()"
            )
        return super()._create(model_class, *args, **kwargs)

    @classmethod
    def _generate(cls, strategy, params):
        if strategy != CREATE_STRATEGY:
            return super()._generate(strategy, params)

        with cls._commit_when_done():
            return super()._generate(strategy, params)

    @classmethod
    def create_batch(cls, size, **kwargs):
        with cls._commit_when_done():
            return super().create_batch(size, **kwargs)

    @staticmethod
    @contextlib.contextmanager
    def _commit_when_done() -> Generator[None]:
        """
        Commit when the outermost create call finishes, nested calls don't commit.

        This makes it so our factories no longer commit every part of a factory
        chain (eg. subfactories or related factories), and instead the commit occurs
        only at the end.
        """
        global _create_depth
        _create_depth += 1
        try:
            yield
            # Nothing is committed if creation fails partway through
            if _create_depth == 1 and _db_session is not None:
                _db_session.commit()
        finally:
            _create_depth -= 1


class RoleFactory(BaseFactory):
    class Meta:
        model = user_models.Role

    user_id = factory.LazyAttribute(lambda u: u.user.id)
    user = factory.SubFactory("tests.src.db.models.factories.UserFactory", roles=[])

    role_type = factory.Iterator(list(RoleType))


class UserFactory(BaseFactory):
    class Meta:
        model = user_models.User

    id = Generators.UuidObj
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    phone_number = "123-456-7890"
    date_of_birth = factory.Faker("date_object")
    is_active = factory.Faker("boolean")

    roles = factory.Faker(
        "random_elements",
        length=factory.LazyFunction(lambda: random.randint(1, 2)),
        elements=list(RoleType),
        unique=True,
    )


###################
# Test Factories
###################


class ExampleTableFactory(BaseFactory):
    class Meta:
        model = db_test_models.ExampleTable

    example_id = Generators.UuidObj

    description = factory.Faker("paragraph", nb_sentences=1)
    my_count = factory.Faker("random_int", min=1, max=10)

    friends = factory.RelatedFactoryList(
        "tests.src.db.models.factories.FriendTableFactory",
        factory_related_name="example",
        size=lambda: random.randint(1, 3),
    )


class FriendTableFactory(BaseFactory):
    class Meta:
        model = db_test_models.FriendTable

    friend_id = Generators.UuidObj

    example = factory.SubFactory(ExampleTableFactory)
    example_id = factory.LazyAttribute(lambda f: f.example.example_id)

    friend_types = factory.Faker(
        "random_elements",
        length=factory.LazyFunction(lambda: random.randint(1, 3)),
        elements=list(db_test_models.FriendType),
        unique=True,
    )
