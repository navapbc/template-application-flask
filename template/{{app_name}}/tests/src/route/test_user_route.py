import dataclasses
import operator
import uuid
from datetime import UTC, datetime

import faker
import pytest

from src.db.models.user_models import RoleType
from tests.src.db.models.factories import RoleFactory, UserFactory
from tests.src.util.parametrize_utils import powerset

fake = faker.Faker()


def get_base_request():
    return {
        "first_name": fake.first_name(),
        "middle_name": fake.first_name(),
        "last_name": fake.last_name(),
        "date_of_birth": "2022-01-01",
        "phone_number": "123-456-7890",
        "is_active": True,
        "roles": ["ADMIN", "USER"],
    }


def get_search_request(
    phone_number: str | None = None,
    is_active: bool | None = None,
    role_type: str | None = None,
    page_offset: int = 1,
    page_size: int = 5,
    sort_order: list[dict] | None = None,
):
    if sort_order is None:
        sort_order = [{"order_by": "id", "sort_direction": "descending"}]

    req = {
        "paging": {"page_offset": page_offset, "page_size": page_size},
        "sort_order": sort_order,
    }

    if phone_number is not None:
        req["phone_number"] = phone_number

    if is_active is not None:
        req["is_active"] = is_active

    if role_type is not None:
        req["role_type"] = role_type

    return req


def get_field_errors(response) -> dict[str, list[str]]:
    """Group the errors of a validation error response by field, eg. {"first_name": ["Field required"]}"""
    response_json = response.json()
    assert response_json["message"] == "Validation error"
    assert response_json["status_code"] == 422

    field_errors: dict[str, list[str]] = {}
    for error in response_json["errors"]:
        field_errors.setdefault(error["field"], []).append(error["message"])
    return field_errors


@pytest.fixture
def base_request():
    return get_base_request()


@pytest.fixture
def created_user(client, api_auth_token, base_request):
    response = client.post("/v1/users", json=base_request, headers={"X-Auth": api_auth_token})
    return response.json()["data"]


test_create_and_get_user_data = [
    pytest.param([], [], id="empty roles"),
    pytest.param(["USER", "ADMIN"], ["ADMIN", "USER"], id="all roles"),
    pytest.param(["USER", "USER"], ["USER"], id="duplicate roles"),
]


@pytest.mark.parametrize(("roles", "expected_roles"), test_create_and_get_user_data)
def test_create_and_get_user(client, base_request, api_auth_token, roles, expected_roles):
    # Create a user
    request = {
        **base_request,
        "roles": roles,
    }
    post_response = client.post("/v1/users", json=request, headers={"X-Auth": api_auth_token})
    post_response_data = post_response.json()["data"]
    expected_response = {
        **request,
        "roles": expected_roles,
        "id": post_response_data["id"],
        "created_at": post_response_data["created_at"],
        "updated_at": post_response_data["updated_at"],
    }

    assert post_response.status_code == 201
    assert post_response_data == expected_response
    assert post_response_data["created_at"] is not None
    assert post_response_data["updated_at"] is not None

    # Get the user
    user_id = post_response.json()["data"]["id"]
    get_response = client.get(f"/v1/users/{user_id}", headers={"X-Auth": api_auth_token})

    assert get_response.status_code == 200

    get_response_data = get_response.json()["data"]
    assert get_response_data == expected_response


test_create_user_bad_request_data = [
    pytest.param(
        {},
        {
            "first_name": ["Field required"],
            "last_name": ["Field required"],
            "phone_number": ["Field required"],
            "date_of_birth": ["Field required"],
            "is_active": ["Field required"],
            "roles": ["Field required"],
        },
        id="missing all required fields",
    ),
    pytest.param(
        {
            "first_name": 1,
            "middle_name": 2,
            "last_name": 3,
            "date_of_birth": 4,
            "phone_number": 5,
            "is_active": 6,
            "roles": 7,
        },
        {
            "first_name": ["Input should be a valid string"],
            "middle_name": ["Input should be a valid string"],
            "last_name": ["Input should be a valid string"],
            "phone_number": ["Input should be a valid string"],
            # Pydantic treats an integer as a unix timestamp
            "date_of_birth": [
                "Datetimes provided to dates should have zero time - e.g. be exact dates"
            ],
            "is_active": ["Input should be a valid boolean, unable to interpret input"],
            "roles": ["Input should be a valid set"],
        },
        id="invalid types",
    ),
    pytest.param(
        get_base_request() | {"roles": ["Mime", "Clown"]},
        {
            "roles.0": ["Input should be 'USER' or 'ADMIN'"],
            "roles.1": ["Input should be 'USER' or 'ADMIN'"],
        },
        id="invalid role type",
    ),
    pytest.param(
        get_base_request() | {"phone_number": "1234"},
        {
            "phone_number": [
                "String should match pattern '^([0-9]|\\*){3}\\-([0-9]|\\*){3}\\-[0-9]{4}$'"
            ],
        },
        id="invalid phone number",
    ),
]


@pytest.mark.parametrize("request_data,expected_response_data", test_create_user_bad_request_data)
def test_create_user_bad_request(client, api_auth_token, request_data, expected_response_data):
    response = client.post("/v1/users", json=request_data, headers={"X-Auth": api_auth_token})
    assert response.status_code == 422

    assert get_field_errors(response) == expected_response_data


def test_create_user_bad_request_values(client, api_auth_token):
    request_data = get_base_request() | {"phone_number": "1234"}
    del request_data["first_name"]
    response = client.post("/v1/users", json=request_data, headers={"X-Auth": api_auth_token})
    assert response.status_code == 422

    # An invalid field echoes its value, but a missing field has none, so
    # the rest of the request isn't echoed back for it
    values = {error["field"]: error.get("value") for error in response.json()["errors"]}
    assert values == {"first_name": None, "phone_number": "1234"}


def test_put_user(client, api_auth_token, created_user):
    user_id = created_user["id"]
    put_request = get_base_request() | {"roles": ["USER"]}
    put_response = client.put(
        f"/v1/users/{user_id}", json=put_request, headers={"X-Auth": api_auth_token}
    )
    put_response_data = put_response.json()["data"]
    expected_response_data = {
        **put_request,
        "id": user_id,
        "created_at": created_user["created_at"],
        "updated_at": put_response_data["updated_at"],
    }

    assert put_response.status_code == 200
    assert put_response_data == expected_response_data

    get_response = client.get(f"/v1/users/{user_id}", headers={"X-Auth": api_auth_token})
    assert get_response.json()["data"] == expected_response_data


def test_put_user_clears_omitted_optional_fields(client, api_auth_token, created_user):
    # PUT is a full replace, so leaving out an optional field clears it
    assert created_user["middle_name"] is not None

    user_id = created_user["id"]
    put_request = get_base_request()
    del put_request["middle_name"]

    put_response = client.put(
        f"/v1/users/{user_id}", json=put_request, headers={"X-Auth": api_auth_token}
    )
    assert put_response.status_code == 200
    assert put_response.json()["data"]["middle_name"] is None

    get_response = client.get(f"/v1/users/{user_id}", headers={"X-Auth": api_auth_token})
    assert get_response.json()["data"]["middle_name"] is None


def test_put_user_requires_all_fields(client, api_auth_token, created_user):
    # Unlike a PATCH, a partial update is rejected
    user_id = created_user["id"]
    put_response = client.put(
        f"/v1/users/{user_id}",
        json={"first_name": fake.first_name()},
        headers={"X-Auth": api_auth_token},
    )

    assert put_response.status_code == 422
    assert get_field_errors(put_response) == {
        "last_name": ["Field required"],
        "phone_number": ["Field required"],
        "date_of_birth": ["Field required"],
        "is_active": ["Field required"],
        "roles": ["Field required"],
    }


@pytest.mark.parametrize("initial_roles", list(powerset(["ADMIN", "USER"])))
@pytest.mark.parametrize("updated_roles", list(powerset(["ADMIN", "USER"])))
def test_put_user_roles(client, base_request, api_auth_token, initial_roles, updated_roles):
    post_request = {
        **base_request,
        "roles": initial_roles,
    }
    created_user = client.post(
        "/v1/users", json=post_request, headers={"X-Auth": api_auth_token}
    ).json()["data"]
    user_id = created_user["id"]

    put_request = {**base_request, "roles": updated_roles}
    put_response = client.put(
        f"/v1/users/{user_id}", json=put_request, headers={"X-Auth": api_auth_token}
    )
    put_response_data = put_response.json()["data"]
    expected_response_data = {
        **created_user,
        "roles": sorted(updated_roles),
        "updated_at": put_response_data["updated_at"],
    }

    assert put_response.status_code == 200
    assert put_response_data == expected_response_data

    get_response = client.get(f"/v1/users/{user_id}", headers={"X-Auth": api_auth_token})
    get_response_data = get_response.json()["data"]

    assert get_response_data == expected_response_data


@pytest.fixture(scope="module")
def setup_search_user_test(db_session, enable_factory_create):
    # Create a variety of users that we can search against

    # Users are split into two groups that share a created_at/updated_at
    # so that sorting on multiple fields has ties for the later fields to break
    earlier = datetime(2024, 1, 1, tzinfo=UTC)
    later = datetime(2024, 6, 1, tzinfo=UTC)

    # No roles
    UserFactory.create(phone_number="111-111-1111", is_active=True, roles=[], created_at=earlier)
    UserFactory.create(phone_number="111-111-1111", is_active=False, roles=[], created_at=earlier)

    # Just a user
    UserFactory.create(
        phone_number="222-222-2222", is_active=True, roles=[RoleType.USER], created_at=later
    )

    # Just an admin
    UserFactory.create(
        phone_number="222-222-2222", is_active=False, roles=[RoleType.ADMIN], created_at=later
    )

    # User and admin
    UserFactory.create(
        phone_number="333-333-3333",
        is_active=True,
        roles=[RoleType.USER, RoleType.ADMIN],
        created_at=later,
    )


@dataclasses.dataclass
class SearchExpectedValues:
    total_pages: int
    total_records: int

    response_record_count: int


@pytest.mark.parametrize(
    "search_request,expected_values",
    [
        # No filters, varying page sizes
        (
            get_search_request(),
            SearchExpectedValues(total_pages=1, total_records=5, response_record_count=5),
        ),
        (
            get_search_request(page_offset=2, page_size=1),
            SearchExpectedValues(total_pages=5, total_records=5, response_record_count=1),
        ),
        (
            get_search_request(page_offset=3, page_size=2),
            SearchExpectedValues(total_pages=3, total_records=5, response_record_count=1),
        ),
        (
            get_search_request(page_offset=200),
            SearchExpectedValues(total_pages=1, total_records=5, response_record_count=0),
        ),
        # No filters, varying sorts
        (
            get_search_request(sort_order=[{"order_by": "id", "sort_direction": "ascending"}]),
            SearchExpectedValues(total_pages=1, total_records=5, response_record_count=5),
        ),
        (
            get_search_request(
                sort_order=[{"order_by": "created_at", "sort_direction": "ascending"}]
            ),
            SearchExpectedValues(total_pages=1, total_records=5, response_record_count=5),
        ),
        (
            get_search_request(
                sort_order=[{"order_by": "updated_at", "sort_direction": "descending"}]
            ),
            SearchExpectedValues(total_pages=1, total_records=5, response_record_count=5),
        ),
        # No filters, multiple sorts
        (
            get_search_request(
                sort_order=[
                    {"order_by": "created_at", "sort_direction": "ascending"},
                    {"order_by": "id", "sort_direction": "descending"},
                ]
            ),
            SearchExpectedValues(total_pages=1, total_records=5, response_record_count=5),
        ),
        (
            get_search_request(
                sort_order=[
                    {"order_by": "updated_at", "sort_direction": "descending"},
                    {"order_by": "created_at", "sort_direction": "ascending"},
                    {"order_by": "id", "sort_direction": "ascending"},
                ]
            ),
            SearchExpectedValues(total_pages=1, total_records=5, response_record_count=5),
        ),
        # Varying filters
        (
            get_search_request(phone_number="111-111-1111"),
            SearchExpectedValues(total_pages=1, total_records=2, response_record_count=2),
        ),
        (
            get_search_request(phone_number="111-111-1111", is_active=True),
            SearchExpectedValues(total_pages=1, total_records=1, response_record_count=1),
        ),
        (
            get_search_request(phone_number="111-111-1111", role_type="USER"),
            SearchExpectedValues(total_pages=0, total_records=0, response_record_count=0),
        ),
        (
            get_search_request(phone_number="222-222-2222", role_type="USER"),
            SearchExpectedValues(total_pages=1, total_records=1, response_record_count=1),
        ),
        (
            get_search_request(role_type="USER"),
            SearchExpectedValues(total_pages=1, total_records=2, response_record_count=2),
        ),
        (
            get_search_request(role_type="ADMIN"),
            SearchExpectedValues(total_pages=1, total_records=2, response_record_count=2),
        ),
        (
            get_search_request(phone_number="444-444-4444"),
            SearchExpectedValues(total_pages=0, total_records=0, response_record_count=0),
        ),
    ],
)
def test_search_user(
    client, api_auth_token, db_session, setup_search_user_test, search_request, expected_values
):
    # This test relies on the users created in setup_search_user_test
    # See that fixture for specific values we're querying against
    resp = client.post("/v1/users/search", json=search_request, headers={"X-Auth": api_auth_token})

    search_response = resp.json()
    assert resp.status_code == 200

    pagination_info = search_response["pagination_info"]
    assert pagination_info["page_offset"] == search_request["paging"]["page_offset"]
    assert pagination_info["page_size"] == search_request["paging"]["page_size"]
    assert pagination_info["sort_order"] == search_request["sort_order"]

    assert pagination_info["total_pages"] == expected_values.total_pages
    assert pagination_info["total_records"] == expected_values.total_records

    searched_users = search_response["data"]
    assert len(searched_users) == expected_values.response_record_count

    # Verify data is sorted as expected. Python's sort is stable, so sorting
    # by each field from last to first gives the same order as the query.
    resorted_users = searched_users
    for sort in reversed(pagination_info["sort_order"]):
        resorted_users = sorted(
            resorted_users,
            key=operator.itemgetter(sort["order_by"]),
            reverse=sort["sort_direction"] == "descending",
        )
    assert resorted_users == searched_users


def test_search_user_by_role_sorts_by_user_fields(client, api_auth_token, enable_factory_create):
    # The roles are created in the opposite order to their users, so sorting by the
    # joined Role table's created_at, rather than the user's, would be caught
    older_user = UserFactory.create(
        phone_number="444-444-4444", roles=[], created_at=datetime(2020, 1, 1, tzinfo=UTC)
    )
    newer_user = UserFactory.create(
        phone_number="444-444-4444", roles=[], created_at=datetime(2021, 1, 1, tzinfo=UTC)
    )
    RoleFactory.create(
        user=older_user, role_type=RoleType.USER, created_at=datetime(2021, 1, 1, tzinfo=UTC)
    )
    RoleFactory.create(
        user=newer_user, role_type=RoleType.USER, created_at=datetime(2020, 1, 1, tzinfo=UTC)
    )

    search_request = get_search_request(
        phone_number="444-444-4444",
        role_type="USER",
        sort_order=[{"order_by": "created_at", "sort_direction": "ascending"}],
    )
    resp = client.post("/v1/users/search", json=search_request, headers={"X-Auth": api_auth_token})

    assert resp.status_code == 200
    assert [user["id"] for user in resp.json()["data"]] == [str(older_user.id), str(newer_user.id)]


test_search_user_bad_request_data = [
    pytest.param(
        get_search_request(sort_order=[]),
        {"sort_order": ["List should have at least 1 item after validation, not 0"]},
        id="no sorting",
    ),
    pytest.param(
        get_search_request(sort_order=[{"order_by": "id", "sort_direction": "ascending"}] * 6),
        {"sort_order": ["List should have at most 5 items after validation, not 6"]},
        id="too much sorting",
    ),
    pytest.param(
        get_search_request(sort_order=[{"order_by": "first_name", "sort_direction": "ascending"}]),
        {"sort_order.0.order_by": ["Input should be 'id', 'created_at' or 'updated_at'"]},
        id="invalid order_by",
    ),
]


@pytest.mark.parametrize("request_data,expected_response_data", test_search_user_bad_request_data)
def test_search_user_bad_request(client, api_auth_token, request_data, expected_response_data):
    response = client.post(
        "/v1/users/search", json=request_data, headers={"X-Auth": api_auth_token}
    )
    assert response.status_code == 422

    assert get_field_errors(response) == expected_response_data


test_unauthorized_data = [
    pytest.param("post", "/v1/users", get_base_request(), id="post"),
    pytest.param("get", f"/v1/users/{uuid.uuid4()}", None, id="get"),
    pytest.param("put", f"/v1/users/{uuid.uuid4()}", get_base_request(), id="put"),
]


@pytest.mark.parametrize("method,url,body", test_unauthorized_data)
def test_unauthorized(client, method, url, body, api_auth_token):
    expected_message = (
        "The server could not verify that you are authorized to access the URL requested"
    )
    response = client.request(method, url, json=body, headers={"X-Auth": "incorrect token"})

    assert response.status_code == 401
    assert response.json()["message"] == expected_message


test_not_found_data = [
    pytest.param("get", None, id="get"),
    pytest.param("put", get_base_request(), id="put"),
]


@pytest.mark.parametrize("method,body", test_not_found_data)
def test_not_found(client, api_auth_token, method, body):
    user_id = uuid.uuid4()
    url = f"/v1/users/{user_id}"
    response = client.request(method, url, json=body, headers={"X-Auth": api_auth_token})

    assert response.status_code == 404
    assert response.json()["message"] == f"Could not find user with ID {user_id}"


def test_missing_auth_header(client, api_auth_token):
    response = client.get(f"/v1/users/{uuid.uuid4()}")

    assert response.status_code == 401
    assert response.json()["message"] == (
        "The server could not verify that you are authorized to access the URL requested"
    )


def test_invalid_user_id(client, api_auth_token):
    response = client.get("/v1/users/not-a-uuid", headers={"X-Auth": api_auth_token})

    assert response.status_code == 422
    assert list(get_field_errors(response).keys()) == ["user_id"]


def test_request_body_too_large(client, api_auth_token):
    # The default max request body size is 1 MiB
    request = get_base_request() | {"first_name": "a" * (1024 * 1024)}
    response = client.post("/v1/users", json=request, headers={"X-Auth": api_auth_token})

    assert response.status_code == 413
    # Uses our standard error response format
    assert response.json()["message"] == "Content Too Large"
    assert response.json()["status_code"] == 413


def test_request_body_too_large_without_content_length(client, api_auth_token):
    # A body sent in chunks has no Content-Length, so the size is checked as it's read
    def chunks():
        for _ in range(11):
            yield b"a" * (100 * 1024)

    response = client.post(
        "/v1/users",
        content=chunks(),
        headers={"X-Auth": api_auth_token, "Content-Type": "application/json"},
    )

    assert response.status_code == 413
    assert response.json()["message"] == "Content Too Large"
    assert response.json()["status_code"] == 413
