import anyio.to_thread
from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.adapters.db.fastapi_db as fastapi_db
from src.app import build_lifespan


class DummyDBClient:
    def __init__(self):
        self.disposed = False

    def dispose(self):
        self.disposed = True


def test_lifespan():
    app = FastAPI(lifespan=build_lifespan(thread_pool_size=7))
    db_client = DummyDBClient()
    fastapi_db.register_db_client(db_client, app)  # type: ignore[arg-type]

    @app.get("/thread-pool-size")
    async def thread_pool_size():
        return anyio.to_thread.current_default_thread_limiter().total_tokens

    # Using the client as a context manager runs the startup and shutdown
    with TestClient(app) as client:
        # Startup configured the threadpool size
        assert client.get("/thread-pool-size").json() == 7
        assert db_client.disposed is False

    # Shutdown closed the DB connections
    assert db_client.disposed is True
