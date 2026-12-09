from collections.abc import Sequence

from sqlalchemy import asc, desc, select
from sqlalchemy.orm import selectinload

import src.adapters.db as db
from src.api.schemas.pagination_schema import PaginationInfoSchema
from src.api.users.user_schemas import UserSearchSchema
from src.db.models.user_models import Role, User
from src.pagination.paginator import Paginator


def search_user(
    db_session: db.Session, search_user_params: UserSearchSchema
) -> tuple[Sequence[User], PaginationInfoSchema]:
    with db_session.begin():
        return _search_user(db_session, search_user_params)


def _search_user(
    db_session: db.Session, search_user_params: UserSearchSchema
) -> tuple[Sequence[User], PaginationInfoSchema]:
    # Create the base select statement
    stmt = select(User).options(selectinload(User.link_roles))

    # Attach the sorting, each order_by call adds to the previous ones
    for sort in search_user_params.sort_order:
        sort_fn = asc if sort.is_ascending else desc
        stmt = stmt.order_by(sort_fn(sort.order_by))

    # Attach any filters
    if search_user_params.phone_number is not None:
        stmt = stmt.where(User.phone_number == search_user_params.phone_number)

    if search_user_params.is_active is not None:
        stmt = stmt.where(User.is_active == search_user_params.is_active)

    if search_user_params.role_type is not None:
        stmt = stmt.join(Role).where(Role.role_type == search_user_params.role_type)

    # Call the paginator and fetch pagination info to return
    paginator: Paginator[User] = Paginator(
        User, stmt, db_session, page_size=search_user_params.paging.page_size
    )
    users = paginator.page_at(page_offset=search_user_params.paging.page_offset)
    pagination_info = PaginationInfoSchema.from_pagination_schema(search_user_params, paginator)

    return users, pagination_info
