import logging
from datetime import date
from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.ext.associationproxy import AssociationProxy, association_proxy
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.adapters.db.lookup.lookup_column import LookupColumn
from src.constants.lookup_constants import RoleType
from src.db.models.base import Base, IdMixin, TimestampMixin
from src.db.models.lookup_models import LkRoleType

logger = logging.getLogger(__name__)


class User(Base, IdMixin, TimestampMixin):
    __tablename__ = "user"

    first_name: Mapped[str]
    middle_name: Mapped[str | None]
    last_name: Mapped[str]
    phone_number: Mapped[str]
    date_of_birth: Mapped[date]
    is_active: Mapped[bool]

    link_roles: Mapped[set[Role]] = relationship(
        "Role", back_populates="user", cascade="all, delete-orphan"
    )

    # The user's roles as plain RoleType values, rather than the Role rows in link_roles.
    # Reading it gives the role_type of each Role, and assigning RoleTypes creates
    # a Role for each, so the rest of the code doesn't need to handle Role objects
    # directly, eg. User(roles=[RoleType.USER]).
    #
    # It's a set, so a user can only have each role once, and assigning duplicates
    # like [RoleType.USER, RoleType.USER] gives just one. Sets have no order,
    # so sort the roles if you need a consistent order.
    roles: AssociationProxy[set[RoleType]] = association_proxy(
        "link_roles", "role_type", creator=lambda obj: Role(role_type=obj)
    )


class Role(Base, TimestampMixin):
    __tablename__ = "role"
    user_id: Mapped[UUID] = mapped_column(ForeignKey(User.id), primary_key=True)
    user: Mapped[User] = relationship(User, back_populates="link_roles")

    role_type: Mapped[RoleType] = mapped_column(
        "role_type_id",
        LookupColumn(LkRoleType),
        ForeignKey(LkRoleType.role_type_id),
        primary_key=True,
    )
