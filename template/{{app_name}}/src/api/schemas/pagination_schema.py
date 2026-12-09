from collections.abc import Sequence
from enum import StrEnum
from typing import Self

from pydantic import Field

from src.api.schemas.base_schema import RequestSchema, ResponseSchema
from src.pagination.paginator import Paginator


class SortDirection(StrEnum):
    ASCENDING = "ascending"
    DESCENDING = "descending"


class SortOrderSchema(RequestSchema):
    """A field to sort by, and the direction to sort it"""

    # Endpoints should subclass this and restrict which fields can be
    # sorted on by overriding order_by with a Literal, and then override
    # PaginationRequestSchema.sort_order to use it. This docstring is published in
    # the OpenAPI spec, so keep developer guidance in this comment instead:
    #
    #     class MySortOrderSchema(SortOrderSchema):
    #         order_by: Literal["id", "created_at", "updated_at"] = Field(
    #             description="The field to sort the response by"
    #         )
    #
    #     class MySearchSchema(PaginationRequestSchema):
    #         sort_order: list[MySortOrderSchema] = Field(
    #             min_length=1, max_length=5, description="The fields to sort by, applied in order"
    #         )

    order_by: str = Field(description="The field to sort the response by")
    sort_direction: SortDirection = Field(
        description="Whether to sort the response ascending or descending"
    )

    @property
    def is_ascending(self) -> bool:
        return self.sort_direction == SortDirection.ASCENDING


class PagingSchema(RequestSchema):
    page_size: int = Field(ge=1, description="The size of the page to fetch", examples=[25])
    page_offset: int = Field(
        ge=1, description="The page number to fetch, starts counting from 1", examples=[1]
    )


class PaginationRequestSchema(RequestSchema):
    # Sequence rather than list so subclasses can narrow it, eg. to list[MySortOrderSchema]
    sort_order: Sequence[SortOrderSchema] = Field(
        min_length=1, max_length=5, description="The fields to sort by, applied in order"
    )
    paging: PagingSchema


class PaginationInfoSchema(ResponseSchema):
    """Part of the response that tells the caller about the pagination that was applied"""

    page_offset: int = Field(description="The page number that was fetched", examples=[1])
    page_size: int = Field(description="The size of the page fetched", examples=[25])

    sort_order: list[SortOrderSchema] = Field(
        description="The sorting that was applied to the records, in order"
    )

    total_records: int = Field(description="The total number of records fetchable", examples=[42])
    total_pages: int = Field(
        description="The total number of pages that can be fetched", examples=[2]
    )

    @classmethod
    def from_pagination_schema(
        cls, pagination_schema: PaginationRequestSchema, paginator: Paginator
    ) -> Self:
        return cls(
            page_offset=pagination_schema.paging.page_offset,
            page_size=pagination_schema.paging.page_size,
            sort_order=pagination_schema.sort_order,
            total_records=paginator.total_records,
            total_pages=paginator.total_pages,
        )
