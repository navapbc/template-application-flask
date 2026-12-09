from collections.abc import Iterator

import click

from src.cli.main import cli
from src.task.background_task import get_background_task_name


def iter_commands(
    group: click.Group, path: tuple[str, ...] = ()
) -> Iterator[tuple[str, click.Command]]:
    for name, command in group.commands.items():
        if isinstance(command, click.Group):
            yield from iter_commands(command, (*path, name))
        else:
            yield " ".join((*path, name)), command


def test_all_commands_are_background_tasks():
    # background_task sets up logging for a command, without it the command's logs are lost
    missing = [
        path
        for path, command in iter_commands(cli)
        if get_background_task_name(command.callback) is None
    ]
    assert missing == [], "CLI commands missing the @background_task decorator"


def test_task_names_are_unique():
    task_names = [get_background_task_name(command.callback) for _, command in iter_commands(cli)]
    assert len(task_names) == len(set(task_names))
