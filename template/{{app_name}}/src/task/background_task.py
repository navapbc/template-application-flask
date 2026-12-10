"""Decorator for the entrypoint of a process that runs outside of the API.

Usage:
    from src.task.background_task import background_task

    @background_task("my-task")
    def main() -> None:
        ...

For CLI commands, put it on the command itself, below the click command decorator:

    @cli.command("my-command")
    @click.option(...)
    @background_task("my-command")
    def my_command(...) -> None:
        ...
"""

import functools
import logging
import sys
import time
import uuid
from collections.abc import Callable
from typing import Any

import src.logging
from src.logging.api_logger import add_extra_data_to_global_logs, init_general_logging

logger = logging.getLogger(__name__)


def background_task[**P, T](task_name: str) -> Callable[[Callable[P, T]], Callable[P, T]]:
    """Decorator for the entrypoint of a process that runs outside the API,
    e.g. a script in [project.scripts] of pyproject.toml or a CLI command.

    Sets up logging for the duration of the call, adds task_name and a random
    task_id to every log, logs the start and end of the task with its duration,
    and logs how it ended before exiting:
      - returned, or sys.exit(0): "Completed task"
      - sys.exit(code) with a non-zero code: an error with the code
      - CTRL+C (KeyboardInterrupt): an error, exit status 1
      - any other exception: an error with the traceback, exit status 1

    For CLI commands, errors from click parsing the arguments happen before the
    command is called, those are logged by src.cli.cli_app.run instead.

    Only use this on a process entrypoint, as a failure exits the process.
    """

    def decorator(f: Callable[P, T]) -> Callable[P, T]:
        @functools.wraps(f)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            with src.logging.init(task_name):
                init_general_logging(logging.root, task_name)
                start = time.perf_counter()
                add_extra_data_to_global_logs({
                    "task_name": task_name,
                    "task_id": str(uuid.uuid4()),
                })

                logger.info("Starting task")

                exit_code: int | str | None = 0

                try:
                    # f here is the function being wrapped by @background_task
                    return f(*args, **kwargs)
                except SystemExit as e:
                    # Catches sys.exit(code)
                    exit_code = e.code
                except KeyboardInterrupt:
                    # CTRL+C
                    logger.error("Task interrupted")
                    exit_code = 1
                except Exception:
                    # All other exceptions raised by the task
                    logger.exception("Task failed")
                    exit_code = 1
                finally:
                    _log_exit(exit_code, start)

                # Only reached if the task raised. Exit rather than re-raise, as an exception
                # re-raised from here would be printed again by Python, without our log
                # formatting, once logging is torn down. SystemExit passes through click
                # and src.cli.cli_app.run untouched.
                sys.exit(exit_code)

        return wrapper

    return decorator


def _log_exit(exit_code: Any, start: float) -> None:
    # sys.exit() / sys.exit(0) is a success, anything else a failure
    if exit_code in (0, None):
        logger.info(
            "Completed task",
            extra={"status": "success", "task_duration_ms": _duration_ms(start)},
        )
    else:
        logger.error(
            "Task exited with failure",
            extra={
                "status": "failure",
                "task_duration_ms": _duration_ms(start),
                "task_exit_code": exit_code,
            },
        )


def _duration_ms(start: float) -> float:
    return (time.perf_counter() - start) * 1000
