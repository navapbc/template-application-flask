import os

from pydantic_settings import BaseSettings, SettingsConfigDict

import src
from src.util import file_util

env_file = file_util.join(
    os.path.dirname(os.path.dirname(src.__file__)),
    "config",
    "{}.env".format(os.getenv("ENVIRONMENT", "local")),
)


class PydanticBaseEnvConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=env_file)
