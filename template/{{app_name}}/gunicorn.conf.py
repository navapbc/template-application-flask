"""
Configuration file for the Gunicorn server used to run the application in production environments.

Attributes:
    bind(str): The socket to bind. Formatted as '$HOST:$PORT', see AppConfig.
    workers(int): The number of worker processes for handling requests.
    worker_class(str): Runs each worker as a uvicorn ASGI server, as gunicorn only natively supports WSGI.
    keepalive(int): Seconds to keep an idle connection open for reuse.
    graceful_timeout(int): Seconds workers have to finish in-flight requests when shutting down.
    forwarded_allow_ips(str): Which IPs are trusted to set the X-Forwarded-* headers.

For more information, see https://docs.gunicorn.org/en/stable/configure.html
"""

import os

from src.app_config import AppConfig

app_config = AppConfig()

bind = app_config.host + ":" + str(app_config.port)

# Each uvicorn worker handles many requests at once, so unlike sync workers
# (where the recommendation is two per core), one per core is enough.
# This can be overridden with the WEB_CONCURRENCY env var.
# We use 'os.sched_getaffinity(pid)' not 'os.cpu_count()' because it returns only allowable CPUs.
# os.sched_getaffinity(pid): Return the set of CPUs the process with PID pid is restricted to.
# os.cpu_count(): Return the number of CPUs in the system.
workers = app_config.web_concurrency or len(os.sched_getaffinity(0))

# https://www.uvicorn.org/deployment/#gunicorn
worker_class = "uvicorn_worker.UvicornWorker"

# See AppConfig for details on how to set these, uvicorn's default keepalive is only 5 seconds
keepalive = app_config.keepalive_timeout
graceful_timeout = app_config.graceful_shutdown_timeout

# Behind a load balancer, the X-Forwarded-For and X-Forwarded-Proto headers it sets
# are the real client IP and protocol (https), uvicorn only uses them if the
# load balancer's IP is trusted here.
forwarded_allow_ips = app_config.forwarded_allow_ips
