from fastapi.testclient import TestClient

import src.adapters.db as db


def test_get_healthcheck_200(client):
    response = client.get("/health")
    assert response.status_code == 200


def test_get_healthcheck_500_db_bad_state(app, db_connection, monkeypatch):
    # Make the healthcheck's DB query fail
    def err_method(*args):
        raise Exception("Fake Error")

    monkeypatch.setattr(db.Session, "scalar", err_method)

    # Return the error response, rather than raising the error in the test
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/health")
    assert response.status_code == 500
    assert response.json()["message"] == "Internal Server Error"
