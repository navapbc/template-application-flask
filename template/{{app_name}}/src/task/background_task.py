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
from collections.abc import Callable
from typing import Any

import click

import src.logging
from src.logging.api_logger import add_extra_data_to_global_logs, init_general_logging

logger = logging.getLogger(__name__)

# Attribute set on decorated functions, see get_background_task_name
_TASK_NAME_ATTR = "__background_task_name__"


def background_task[**P, T](task_name: str) -> Callable[[Callable[P, T]], Callable[P, T]]:
    """Decorator for the entrypoint of a process that runs outside the API,
    e.g. a script in [project.scripts] of pyproject.toml or a CLI command.

    Sets up logging for the duration of the call, logs the start and end of
    the task with its duration, and logs how it ended before exiting:
      - returned, or sys.exit(0): "Completed <task_name>"
      - sys.exit(code) or click's ctx.exit(code) with a non-zero code: an error with the code
      - invalid CLI arguments (click.ClickException): an error, then click's usage message
      - CTRL+C (KeyboardInterrupt, or click.Abort during a prompt): an error, exit status 1
      - any other exception: an error with the traceback, exit status 1

    Only use this on a process entrypoint, as a failure exits the process.
    The undecorated function is available as `<func>.__wrapped__`, e.g. for tests.
    """

    def decorator(f: Callable[P, T]) -> Callable[P, T]:
        @functools.wraps(f)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            with src.logging.init(task_name):
                start = time.perf_counter()
                init_general_logging(logging.root, task_name)
                add_extra_data_to_global_logs({"task_name": task_name})

                logger.info("Starting %s", task_name)

                exit_code: int | str | None = 0

                # Note that click's Exit and Abort are RuntimeErrors, so they need to be
                # handled before the generic Exception handler.
                try:
                    return f(*args, **kwargs)
                except SystemExit as e:
                    # Catches sys.exit(code)
                    exit_code = e.code
                except click.exceptions.Exit as e:
                    # Catches ctx.exit(code) in a click command
                    exit_code = e.exit_code
                except click.ClickException as e:
                    # Catches invalid CLI arguments, raised by click while parsing them
                    # (see src.cli.app_group.AppGroup) or by the command itself
                    logger.error("Invalid CLI invocation: %s", _click_error_message(e))
                    # Show click's usage message
                    e.show()
                    exit_code = e.exit_code
                except KeyboardInterrupt, click.Abort:
                    # CTRL+C. Click turns it (and EOF) into an Abort during prompts.
                    logger.error("Task interrupted")
                    exit_code = 1
                except Exception:
                    # All other exceptions raised by the task
                    logger.exception("Task failed")
                    exit_code = 1
                finally:
                    _log_exit(task_name, exit_code, start)

                # Only reached if the task raised. Exit rather than re-raise, as an exception
                # re-raised from here would:
                #  - be printed again by Python, without our log formatting, once
                #    logging is torn down
                #  - be handled again by AppGroup for click errors, which would log them again
                # SystemExit passes through click and AppGroup untouched.
                sys.exit(exit_code)

        setattr(wrapper, _TASK_NAME_ATTR, task_name)
        return wrapper

    return decorator


def get_background_task_name(func: Callable[..., Any] | None) -> str | None:
    """Return the task name a function was decorated with by background_task, if any"""
    return getattr(func, _TASK_NAME_ATTR, None)


def _log_exit(task_name: str, exit_code: Any, start: float) -> None:
    # sys.exit() / sys.exit(0) is a success, anything else a failure
    if exit_code in (0, None):
        logger.info("Completed %s", task_name, extra={"status": "success", "task_duration_ms": _duration_ms(start)})
    else:
        logger.error(
            "Task exited with failure",
            extra={"status": "failure", "task_duration_ms": _duration_ms(start), "task_exit_code": exit_code},
        )


def _click_error_message(e: click.ClickException) -> str:
    # Running a group without a command "fails" with the group's help text as the message
    if isinstance(e, click.exceptions.NoArgsIsHelpError):
        return "no command given"
    return e.format_message()


def _duration_ms(start: float) -> float:
    return (time.perf_counter() - start) * 1000
