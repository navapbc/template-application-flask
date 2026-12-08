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
