import logging
import sys
import time

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

import src.logging.api_logger as api_logger
from tests.lib.assertions import assert_dict_contains


@pytest.fixture
def logger():
    logger = logging.getLogger("src")
    before_level = logger.level

    logger.setLevel(logging.DEBUG)
    # The test client logs every request it makes, which we don't want to
    # mix in with the logs of the app.
    client_logger = logging.getLogger("httpx2")
    before_client_level = client_logger.level
    client_logger.setLevel(logging.WARNING)
    handler = logging.StreamHandler(sys.stdout)
    logger.addHandler(handler)
    yield logger
    logger.setLevel(before_level)
    logger.removeHandler(handler)
    client_logger.setLevel(before_client_level)


@pytest.fixture
def app(logger):
    app = FastAPI(dependencies=[Depends(api_logger.add_route_to_request_logs)])

    @app.get("/hello/{name}")
    def hello(name: str):
        logging.getLogger("src.hello").info(f"hello, {name}!")
        return "ok"

    api_logger.init_app(logger, app, app_name="test_app_name")
    return app


test_request_lifecycle_logs_data = [
    pytest.param(
        "/hello/jane",
        [
            {"msg": "start request"},
            {"msg": "hello, jane!"},
            {
                "msg": "end request",
                "response.status_code": 200,
                "response.content_length": 4,
                "response.content_type": "application/json",
                "response.mimetype": "application/json",
            },
        ],
        id="200",
    ),
    pytest.param(
        "/notfound",
        [
            {"msg": "start request"},
            {
                "msg": "end request",
                "response.status_code": 404,
                "response.content_length": 22,
                "response.content_type": "application/json",
                "response.mimetype": "application/json",
            },
        ],
        id="404",
    ),
]


@pytest.mark.parametrize(
    "route,expected_extras",
    test_request_lifecycle_logs_data,
)
def test_request_lifecycle_logs(
    app: FastAPI, caplog: pytest.LogCaptureFixture, route, expected_extras
):
    TestClient(app).get(route)

    # Assert that the log messages are present
    # There should be the route log message that is logged in the before_request handler
    # as part of every request, followed by the log message in the route handler itself.
    # then the log message in the after_request handler.

    assert len(caplog.records) == len(expected_extras)
    for record, expected_extra in zip(caplog.records, expected_extras, strict=True):
        assert_dict_contains(record.__dict__, expected_extra)


def test_app_context_extra_attributes(app: FastAPI, caplog: pytest.LogCaptureFixture):
    # Assert that extra attributes related to the app context are present in all log records
    expected_extra = {"app.name": "test_app_name"}

    TestClient(app).get("/hello/jane")

    assert len(caplog.records) > 0
    for record in caplog.records:
        assert_dict_contains(record.__dict__, expected_extra)


def test_request_context_extra_attributes(app: FastAPI, caplog: pytest.LogCaptureFixture):
    # Assert that the extra attributes related to the request context are present in all log records
    expected_extra = {
        "request.id": "",
        "request.method": "GET",
        "request.path": "/hello/jane",
        "request.url_rule": "/hello/{name}",
        "request.query.up": "high",
        "request.query.down": "low",
    }

    TestClient(app).get("/hello/jane?up=high&down=low")

    assert len(caplog.records) > 0
    for record in caplog.records:
        assert_dict_contains(record.__dict__, expected_extra)


def test_not_found_request_logs(app: FastAPI, caplog: pytest.LogCaptureFixture):
    # No route matched, so "start request" is logged by the middleware right before
    # "end request", and there is no route to log
    TestClient(app).get("/notfound")

    assert [record.msg for record in caplog.records] == ["start request", "end request"]
    for record in caplog.records:
        assert record.__dict__["request.path"] == "/notfound"
        assert "request.url_rule" not in record.__dict__


def test_validation_error_request_logs(app: FastAPI, caplog: pytest.LogCaptureFixture):
    # The route matched but the request was invalid, "start request" is
    # still logged with the route before the 422 is returned
    @app.get("/items/{item_id}")
    def get_item(item_id: int):
        return "ok"

    response = TestClient(app).get("/items/not-a-number")
    assert response.status_code == 422

    assert [record.msg for record in caplog.records] == ["start request", "end request"]
    for record in caplog.records:
        assert record.__dict__["request.url_rule"] == "/items/{item_id}"


def test_add_extra_log_data_for_current_request(app: FastAPI, caplog: pytest.LogCaptureFixture):
    @app.get("/pet/{name}")
    def pet(name: str):
        api_logger.add_extra_data_to_current_request_logs({"pet.name": name})
        logging.getLogger("test.pet").info(f"petting {name}")
        return "ok"

    TestClient(app).get("/pet/kitty")

    last_record = caplog.records[-1]
    assert_dict_contains(last_record.__dict__, {"pet.name": "kitty"})


def test_log_response_time(app: FastAPI, caplog: pytest.LogCaptureFixture):
    @app.get("/sleep")
    def sleep():
        time.sleep(0.1)  # 0.1 s = 100 ms
        return "ok"

    TestClient(app).get("/sleep")

    last_record = caplog.records[-1]
    assert "response.time_ms" in last_record.__dict__
    response_time_ms = last_record.__dict__["response.time_ms"]
    expected_response_time_ms = 100  # ms
    allowed_error = 20  # ms

    assert response_time_ms == pytest.approx(expected_response_time_ms, abs=allowed_error)


def test_add_extra_log_data_outside_request():
    with pytest.raises(Exception, match="Must be in a request context"):
        api_logger.add_extra_data_to_current_request_logs({"pet.name": "kitty"})


def test_extra_log_data_does_not_leak_between_requests(
    app: FastAPI, caplog: pytest.LogCaptureFixture
):
    @app.get("/pet/{name}")
    def pet(name: str):
        api_logger.add_extra_data_to_current_request_logs({"pet.name": name})
        return "ok"

    client = TestClient(app)
    client.get("/pet/kitty")
    caplog.clear()
    client.get("/hello/jane")

    assert len(caplog.records) > 0
    for record in caplog.records:
        assert "pet.name" not in record.__dict__
