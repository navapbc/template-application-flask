from dataclasses import dataclass
from typing import Any

import pytest
from pydantic import Field, ValidationError

from src.api.schemas.base_schema import ResponseSchema
from src.api.schemas.pagination_schema import (
    PaginationInfoSchema,
    SortDirection,
    SortOrderSchema,
)
from src.api.schemas.response_schema import (
    ApiResponseSchema,
    PaginatedApiResponseSchema,
    _get_schema_name,
)


class DummySchema(ResponseSchema):
    name: str = Field(description="A name")


class OtherSchema(ResponseSchema):
    count: int = Field(description="A count")


PAGINATION_INFO = PaginationInfoSchema(
    page_offset=1,
    page_size=25,
    sort_order=[SortOrderSchema(order_by="id", sort_direction=SortDirection.ASCENDING)],
    total_records=2,
    total_pages=1,
)


#####################################
# _get_schema_name
#####################################


@pytest.mark.parametrize(
    "param,expected_name",
    [
        # None, in either form, gets a readable name
        (None, "NullData"),
        (type(None), "NullData"),
        # Plain classes use their own name
        (DummySchema, "DummySchema"),
        (str, "str"),
        (int, "int"),
        # Generics put the args first, then the capitalized origin
        (list[DummySchema], "DummySchemaList"),
        (list[str], "strList"),
        (list[None], "NullDataList"),
        (set[str], "strSet"),
        (dict[str, DummySchema], "strDummySchemaDict"),
        (tuple[DummySchema, OtherSchema], "DummySchemaOtherSchemaTuple"),
        # Nested generics
        (list[list[DummySchema]], "DummySchemaListList"),
        (dict[str, list[DummySchema]], "strDummySchemaListDict"),
        # Unions, including optional, in every spelling
        (DummySchema | None, "DummySchemaNullDataUnion"),
        (DummySchema | OtherSchema, "DummySchemaOtherSchemaUnion"),
        (list[DummySchema | None], "DummySchemaNullDataUnionList"),
    ],
)
def test_get_schema_name(param: Any, expected_name: str) -> None:
    assert _get_schema_name(param) == expected_name


#####################################
# ApiResponseSchema naming
#####################################


@pytest.mark.parametrize(
    "param,expected_name",
    [
        (DummySchema, "DummySchemaResponse"),
        (list[DummySchema], "DummySchemaListResponse"),
        (None, "NullDataResponse"),
        (DummySchema | None, "DummySchemaNullDataUnionResponse"),
        (dict[str, DummySchema], "strDummySchemaDictResponse"),
        (str, "strResponse"),
    ],
)
def test_api_response_schema_name(param: Any, expected_name: str) -> None:
    schema = ApiResponseSchema[param]
    assert schema.__name__ == expected_name
    # The name is what ends up as the OpenAPI component name
    assert schema.model_json_schema(mode="serialization")["title"] == expected_name


@pytest.mark.parametrize(
    "param,expected_name",
    [
        (DummySchema, "DummySchemaPaginatedResponse"),
        (str, "strPaginatedResponse"),
        (DummySchema | None, "DummySchemaNullDataUnionPaginatedResponse"),
    ],
)
def test_paginated_api_response_schema_name(param: Any, expected_name: str) -> None:
    schema = PaginatedApiResponseSchema[param]
    assert schema.__name__ == expected_name
    assert schema.model_json_schema(mode="serialization")["title"] == expected_name


def test_parametrized_schemas_are_cached() -> None:
    # Parametrizing twice should give the same class, otherwise
    # we'd generate duplicate OpenAPI components
    assert ApiResponseSchema[DummySchema] is ApiResponseSchema[DummySchema]
    assert ApiResponseSchema[None] is ApiResponseSchema[None]
    assert PaginatedApiResponseSchema[DummySchema] is PaginatedApiResponseSchema[DummySchema]


def test_different_params_get_distinct_names() -> None:
    names = {
        ApiResponseSchema[DummySchema].__name__,
        ApiResponseSchema[list[DummySchema]].__name__,
        ApiResponseSchema[DummySchema | None].__name__,
        ApiResponseSchema[None].__name__,
        PaginatedApiResponseSchema[DummySchema].__name__,
    }
    assert len(names) == 5


#####################################
# ApiResponseSchema validation
#####################################


def test_api_response_schema_single_object() -> None:
    response = ApiResponseSchema[DummySchema].model_validate({
        "message": "Success",
        "data": {"name": "bob"},
    })

    assert isinstance(response.data, DummySchema)
    assert response.data.name == "bob"
    assert response.status_code == 200
    assert response.warnings == []
    assert response.errors == []


def test_api_response_schema_list() -> None:
    response = ApiResponseSchema[list[DummySchema]].model_validate({
        "message": "Success",
        "data": [{"name": "bob"}, {"name": "alice"}],
    })

    assert all(isinstance(d, DummySchema) for d in response.data)
    assert [d.name for d in response.data] == ["bob", "alice"]


def test_api_response_schema_empty_list() -> None:
    response = ApiResponseSchema[list[DummySchema]].model_validate({
        "message": "Success",
        "data": [],
    })
    assert response.data == []


def test_api_response_schema_primitive() -> None:
    response = ApiResponseSchema[int].model_validate({"message": "Success", "data": 5})
    assert response.data == 5


def test_api_response_schema_none() -> None:
    response = ApiResponseSchema[None].model_validate({"message": "Success", "data": None})
    assert response.data is None
    assert response.model_dump()["data"] is None


def test_api_response_schema_none_rejects_data() -> None:
    with pytest.raises(ValidationError):
        ApiResponseSchema[None].model_validate({"message": "Success", "data": {"name": "bob"}})


def test_api_response_schema_none_still_requires_data_key() -> None:
    # data has no default, even when the type is None
    with pytest.raises(ValidationError):
        ApiResponseSchema[None].model_validate({"message": "Success"})


def test_api_response_schema_optional() -> None:
    schema = ApiResponseSchema[DummySchema | None]

    assert schema.model_validate({"message": "Success", "data": None}).data is None

    response = schema.model_validate({"message": "Success", "data": {"name": "bob"}})
    assert isinstance(response.data, DummySchema)
    assert response.data.name == "bob"


@pytest.mark.parametrize(
    "param,data",
    [
        (DummySchema, None),
        (DummySchema, {"not_name": "bob"}),
        (DummySchema, [{"name": "bob"}]),
        (list[DummySchema], None),
        (list[DummySchema], {"name": "bob"}),
        (list[DummySchema], [{"name": "bob"}, None]),
        (int, "not-an-int"),
    ],
)
def test_api_response_schema_invalid_data(param: Any, data: Any) -> None:
    with pytest.raises(ValidationError):
        ApiResponseSchema[param].model_validate({"message": "Success", "data": data})


@dataclass
class DummyRecord:
    name: str


@dataclass
class DummyResponse:
    message: str
    data: Any
    status_code: int = 200


def test_api_response_schema_from_attributes() -> None:
    # Routes return plain objects (ApiResponse / DB models) rather than dicts
    response = ApiResponseSchema[list[DummySchema]].model_validate(
        DummyResponse(message="Success", data=[DummyRecord("bob"), DummyRecord("alice")])
    )
    assert [d.name for d in response.data] == ["bob", "alice"]

    response_none = ApiResponseSchema[None].model_validate(
        DummyResponse(message="Success", data=None, status_code=201)
    )
    assert response_none.data is None
    assert response_none.status_code == 201


#####################################
# PaginatedApiResponseSchema validation
#####################################


def test_paginated_api_response_schema() -> None:
    response = PaginatedApiResponseSchema[DummySchema].model_validate({
        "message": "Success",
        "data": [{"name": "bob"}, {"name": "alice"}],
        "pagination_info": PAGINATION_INFO,
    })

    assert [d.name for d in response.data] == ["bob", "alice"]
    assert response.pagination_info == PAGINATION_INFO


def test_paginated_api_response_schema_wraps_param_in_list() -> None:
    # PaginatedApiResponseSchema[X] means data is list[X], so a single object is invalid
    with pytest.raises(ValidationError):
        PaginatedApiResponseSchema[DummySchema].model_validate({
            "message": "Success",
            "data": {"name": "bob"},
            "pagination_info": PAGINATION_INFO,
        })


def test_paginated_api_response_schema_requires_pagination_info() -> None:
    with pytest.raises(ValidationError):
        PaginatedApiResponseSchema[DummySchema].model_validate({"message": "Success", "data": []})


def test_paginated_api_response_schema_is_api_response_schema() -> None:
    assert issubclass(PaginatedApiResponseSchema[DummySchema], ApiResponseSchema)


#####################################
# OpenAPI / JSON schema shape
#####################################


def _data_schema(schema: type[ApiResponseSchema]) -> dict:
    return schema.model_json_schema(mode="serialization")["properties"]["data"]


def test_json_schema_data_single_object() -> None:
    assert _data_schema(ApiResponseSchema[DummySchema]) == {"$ref": "#/$defs/DummySchema"}


def test_json_schema_data_list() -> None:
    data = _data_schema(ApiResponseSchema[list[DummySchema]])
    assert data["type"] == "array"
    assert data["items"] == {"$ref": "#/$defs/DummySchema"}


def test_json_schema_data_none() -> None:
    assert _data_schema(ApiResponseSchema[None])["type"] == "null"


def test_json_schema_data_optional() -> None:
    assert _data_schema(ApiResponseSchema[DummySchema | None])["anyOf"] == [
        {"$ref": "#/$defs/DummySchema"},
        {"type": "null"},
    ]


def test_json_schema_paginated_data_is_list() -> None:
    data = _data_schema(PaginatedApiResponseSchema[DummySchema])
    assert data["type"] == "array"
    assert data["items"] == {"$ref": "#/$defs/DummySchema"}
