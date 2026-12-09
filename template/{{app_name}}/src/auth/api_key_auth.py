import logging
import os
import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Request, Security
from fastapi.security import APIKeyHeader

from src.api.route_utils import raise_api_error
from src.logging.api_logger import add_extra_data_to_current_request_logs

logger = logging.getLogger(__name__)

# Defines the header we expect the API key in, and registers
# the security scheme in the OpenAPI spec.
#
# auto_error is disabled so that a missing header goes through
# the same 401 handling as an invalid one in verify_api_key below.
api_key_header = APIKeyHeader(name="X-Auth", scheme_name="ApiKeyAuth", auto_error=False)


@dataclass
class User:
    # WARNING: This is a very rudimentary
    # user for demo purposes and is not
    # a production ready approach. It exists
    # purely to define a rough structure / example
    id: uuid.UUID
    sub_id: str
    username: str

    def get_user_log_attributes(self) -> dict:
        # Note this gets called during authentication
        # to attach the information to every log
        # record for the rest of the request
        return {"current_user.id": str(self.id)}


API_AUTH_USER = User(uuid.uuid4(), "sub_id_1234", "API auth user")


def verify_api_key(
    request: Request, token: Annotated[str | None, Security(api_key_header)]
) -> User:
    """
    FastAPI dependency that authenticates the request. Attach it
    to a router or route to require authentication, eg:

        router = APIRouter(dependencies=[Security(verify_api_key)])

    or, if a route needs the user:

        def my_route(user: ApiKeyUser): ...
    """
    logger.info("Authenticating provided token")

    user = process_token(token)

    # Note that the current user can also be found
    # by depending on verify_api_key (see ApiKeyUser)
    # this is here in case multiple authentication approaches
    # exist in your API, so you don't need to check each
    # one in order to figure out which was actually used
    request.state.current_user = user
    add_extra_data_to_current_request_logs(user.get_user_log_attributes())

    logger.info("Authentication successful")

    return user


ApiKeyUser = Annotated[User, Security(verify_api_key)]


def process_token(token: str | None) -> User:
    # WARNING: this isn't really a production ready
    # auth approach. In reality the user object returned
    # here should be pulled from a DB or auth service, but
    # as there are several types of authentication, we are
    # keeping this pretty basic for the out-of-the-box approach
    expected_auth_token = os.getenv("API_AUTH_TOKEN", None)

    if not expected_auth_token:
        logger.info(
            "Authentication is not setup, please add an API_AUTH_TOKEN environment variable."
        )
        raise_api_error(
            401, "Authentication is not setup properly and the user cannot be authenticated"
        )

    if token != expected_auth_token:
        logger.info("Authentication failed for provided auth token.")
        raise_api_error(
            401, "The server could not verify that you are authorized to access the URL requested"
        )

    return API_AUTH_USER
