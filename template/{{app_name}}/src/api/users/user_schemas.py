import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import Field

from src.api.schemas.base_schema import RequestSchema, ResponseSchema
from src.constants.lookup_constants import RoleType
from src.pagination.pagination_models import PaginationParams, SortingParams

PHONE_NUMBER_PATTERN = r"^([0-9]|\*){3}\-([0-9]|\*){3}\-[0-9]{4}$"


class UserRequestSchema(RequestSchema):
    """Request body for creating (POST) or fully replacing (PUT) a user"""

    first_name: str = Field(description="The user's first name")
    middle_name: str | None = Field(default=None, description="The user's middle name")
    last_name: str = Field(description="The user's last name")
    phone_number: str = Field(
        pattern=PHONE_NUMBER_PATTERN,
        description="The user's phone number",
        examples=["123-456-7890"],
    )
    date_of_birth: date = Field(description="The users date of birth")
    is_active: bool = Field(description="Whether the user is active")
    roles: list[RoleType]


class UserSchema(ResponseSchema):
    id: uuid.UUID
    first_name: str = Field(description="The user's first name")
    middle_name: str | None = Field(default=None, description="The user's middle name")
    last_name: str = Field(description="The user's last name")
    phone_number: str = Field(description="The user's phone number", examples=["123-456-7890"])
    date_of_birth: date = Field(description="The users date of birth")
    is_active: bool = Field(description="Whether the user is active")
    roles: list[RoleType]

    created_at: datetime
    updated_at: datetime


class UserSortingSchema(SortingParams):
    order_by: Literal["id", "created_at", "updated_at"] = Field(
        description="The field to sort the response by"
    )


class UserSearchSchema(PaginationParams):
    # Fields that you can search for users by, only includes a subset of user fields
    phone_number: str | None = Field(
        default=None,
        pattern=PHONE_NUMBER_PATTERN,
        description="The user's phone number",
        examples=["123-456-7890"],
    )
    is_active: bool | None = None
    role_type: RoleType | None = None

    sorting: UserSortingSchema
