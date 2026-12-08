from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from src.pagination.paginator import Paginator


class SortDirection(StrEnum):
    ASCENDING = "ascending"
    DESCENDING = "descending"


class SortingParams(BaseModel):
    """
    The sorting for a paginated endpoint.

    Endpoints should subclass this and restrict which fields can be
    sorted on by overriding order_by with a Literal, for example:

        class MySortingParams(SortingParams):
            order_by: Literal["id", "created_at", "updated_at"] = Field(
                description="The field to sort the response by"
            )
    """

    model_config = ConfigDict(extra="forbid")

    order_by: str = Field(description="The field to sort the response by")
    sort_direction: SortDirection = Field(
        description="Whether to sort the response ascending or descending"
    )

    @property
    def is_ascending(self) -> bool:
        return self.sort_direction == SortDirection.ASCENDING


class PagingParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page_size: int = Field(ge=1, description="The size of the page to fetch", examples=[25])
    page_offset: int = Field(
        ge=1, description="The page number to fetch, starts counting from 1", examples=[1]
    )


class PaginationParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sorting: SortingParams
    paging: PagingParams


class PaginationInfo(BaseModel):
    """Part of the response that tells the caller about the pagination that was applied"""

    model_config = ConfigDict(from_attributes=True)

    page_offset: int = Field(description="The page number that was fetched", examples=[1])
    page_size: int = Field(description="The size of the page fetched", examples=[25])

    order_by: str = Field(description="The field that the records were sorted by", examples=["id"])
    sort_direction: SortDirection = Field(description="The direction the records are sorted")

    total_records: int = Field(description="The total number of records fetchable", examples=[42])
    total_pages: int = Field(
        description="The total number of pages that can be fetched", examples=[2]
    )

    @classmethod
    def from_pagination_models(
        cls, pagination_params: PaginationParams, paginator: Paginator
    ) -> Self:
        return cls(
            page_offset=pagination_params.paging.page_offset,
            page_size=pagination_params.paging.page_size,
            order_by=pagination_params.sorting.order_by,
            sort_direction=pagination_params.sorting.sort_direction,
            total_records=paginator.total_records,
            total_pages=paginator.total_pages,
        )
