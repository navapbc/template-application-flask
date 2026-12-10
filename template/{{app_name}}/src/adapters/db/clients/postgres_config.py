import logging

from pydantic import Field
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class PostgresDBConfig(BaseSettings):
    check_connection_on_init: bool = Field(True, alias="DB_CHECK_CONNECTION_ON_INIT")
    aws_region: str | None = Field(None, alias="AWS_REGION")
    host: str = Field(alias="DB_HOST")
    name: str = Field(alias="DB_NAME")
    username: str = Field(alias="DB_USER")
    # If DB_PASSWORD isn't set, an RDS IAM auth token is generated for each connection
    # instead (see postgres_client.get_connection_parameters), which requires AWS_REGION
    password: str | None = Field(None, alias="DB_PASSWORD")
    db_schema: str = Field("public", alias="DB_SCHEMA")
    port: int = Field(5432, alias="DB_PORT")
    hide_sql_parameter_logs: bool = Field(True, alias="HIDE_SQL_PARAMETER_LOGS")
    ssl_mode: str = Field("require", alias="DB_SSL_MODE")
    # The number of connections each app process keeps open, and how many more it can open
    # temporarily when they're all in use. Each API worker process has its own pool.
    pool_size: int = Field(20, alias="DB_POOL_SIZE")
    pool_max_overflow: int = Field(10, alias="DB_POOL_MAX_OVERFLOW")

    @property
    def max_connections(self) -> int:
        """The most connections a single pool can have open at once"""
        return self.pool_size + self.pool_max_overflow


def get_db_config() -> PostgresDBConfig:
    db_config = PostgresDBConfig()

    logger.info(
        "Constructed database configuration",
        extra={
            "host": db_config.host,
            "dbname": db_config.name,
            "username": db_config.username,
            "password": "***" if db_config.password is not None else None,
            "db_schema": db_config.db_schema,
            "port": db_config.port,
            "hide_sql_parameter_logs": db_config.hide_sql_parameter_logs,
            "pool_size": db_config.pool_size,
            "pool_max_overflow": db_config.pool_max_overflow,
        },
    )

    return db_config
