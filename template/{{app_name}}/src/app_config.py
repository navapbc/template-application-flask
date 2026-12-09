from src.util.env_config import PydanticBaseEnvConfig


class AppConfig(PydanticBaseEnvConfig):
    # Set HOST to 127.0.0.1 by default to avoid other machines on the network
    # from accessing the application. This is especially important if you are
    # running the application locally on a public network. This needs to be
    # overriden to 0.0.0.0 when running in a container
    host: str = "127.0.0.1"
    # TODO [jinja] {{ app_local_port }}
    port: int = 3000

    # For the OpenAPI docs, set whether the auth tokens are stored
    # across refreshes of the page. We only set this to true locally
    persist_authorization_openapi: bool = False

    # Number of gunicorn worker processes in non-local environments, defaults
    # to the number of CPUs.
    # Each worker has its own DB connection pool, so the max number of DB connections
    # per container is web_concurrency * (DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW)
    web_concurrency: int | None = None

    # Max number of requests to sync (`def`) routes and dependencies that each worker
    # runs at once, as FastAPI runs them in a threadpool. Defaults to the max number of
    # DB connections a worker can open (DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW) so requests
    # don't wait on each other for a connection.
    api_thread_pool_size: int | None = None

    # Which IPs are trusted to set the X-Forwarded-* headers (eg. the client IP and
    # whether the request was https) in non-local environments. "*" trusts any, which
    # is only safe as the app is only reachable through the load balancer.
    forwarded_allow_ips: str = "*"

    # Seconds to keep an idle connection open for reuse in non-local environments.
    # Must be longer than the load balancer's idle timeout (60 seconds by default for
    # an AWS ALB), otherwise the app can close a connection just as the load balancer
    # sends a request on it, causing intermittent 502 errors.
    keepalive_timeout: int = 75

    # Seconds workers have to finish in-flight requests when shutting down (eg. on deploys)
    # before being killed. Must be less than how long the container is given to stop
    # (30 seconds by default for ECS) so the app shuts down cleanly before it is killed.
    graceful_shutdown_timeout: int = 25

    # Requests with a larger body than this (in bytes) are rejected with a 413
    max_request_body_size: int = 1024 * 1024  # 1 MiB
