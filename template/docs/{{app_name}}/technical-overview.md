# Technical Overview

- [Key Technologies](#key-technologies)
- [Request operations](#request-operations)
- [Authentication](#authentication)
- [Authorization](#authorization)

## Key Technologies

The API is written in Python, utilizing FastAPI as the web application
framework. Locally it is served by uvicorn, and in deployed environments by
gunicorn running uvicorn workers (see `gunicorn.conf.py`). The API is described
in the code via pydantic models, from which FastAPI generates the OpenAPI
specification.

SQLAlchemy is the ORM, with migrations driven by Alembic. pydantic is used in
many spots for parsing data (and often serializing it to json or plain
dictionaries). Where pydantic is not used, plain Python dataclasses are
generally preferred.

- [OpenAPI Specification][oas-docs]
- [FastAPI][fastapi-home] ([source code][fastapi-src])
- [SQLAlchemy][sqlalchemy-home] ([source code][sqlalchemy-src])
- [Alembic][alembic-home] ([source code][alembic-src])
- [pydantic][pydantic-home] ([source code][pydantic-src])
- [uv](https://docs.astral.sh/uv/) - Python dependency management

[oas-docs]: https://spec.openapis.org/oas/v3.1.0
[oas-swagger-docs]: https://swagger.io/docs/specification/about/

[fastapi-home]: https://fastapi.tiangolo.com/
[fastapi-src]: https://github.com/fastapi/fastapi

[pydantic-home]: https://docs.pydantic.dev/
[pydantic-src]: https://github.com/pydantic/pydantic

[sqlalchemy-home]: https://www.sqlalchemy.org/
[sqlalchemy-src]: https://github.com/sqlalchemy/sqlalchemy

[alembic-home]: https://alembic.sqlalchemy.org/en/latest/
[alembic-src]: https://github.com/sqlalchemy/alembic

## Request operations

The app is assembled in `create_app()` in `src/app.py`. When a request comes in,
it goes through these steps in order:

1. **Request logging** (`RequestLoggingMiddleware` in `src/logging/api_logger.py`)
   adds data about the request to every log made while handling it: `request.method`,
   `request.path`, `request.id` (from the `X-Amzn-RequestId` header, if present),
   a random `request.internal_id`, and any query parameters as `request.query.<key>`.
2. **Body size limit** (`RequestBodyLimitMiddleware` in `src/api/request_body_limit.py`)
   rejects requests whose `Content-Length` is over `MAX_REQUEST_BODY_SIZE` (1 MiB by
   default) with a 413, before any route runs.
3. **Routing**, FastAPI finds the matching route, or returns a 404.
4. **Dependencies** run, in this order:
   - `add_route_to_request_logs` (on every route) adds the route's path template as
     `request.url_rule` to the logs, and logs `start request`.
   - Router dependencies, like `verify_api_key` for authentication (see below).
   - The route's own parameters: request data is validated against the route's
     pydantic models, and dependencies like `DbSession` create a database session.
5. **The route** runs, calling services with the database session. Sync (`def`) routes
   and dependencies run in a thread pool, which limits how many requests each worker
   handles at once (`API_THREAD_POOL_SIZE`, by default the number of DB connections a
   worker can open, `DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW`).
6. **The response is sent**, then the database session is closed, and finally
   `end request` is logged with `response.status_code` and `response.time_ms`.
   For requests that never reached a route (like a 404 or 413), `start request`
   is logged here too, just before `end request`.

```mermaid
flowchart TD
    request(["Request"]) --> logging["Request logging middleware<br/>adds request data to logs"]
    logging --> limit{"Content-Length over<br/>MAX_REQUEST_BODY_SIZE?"}
    limit -->|yes| r413["413"]
    limit -->|no| routing{"Matching route?"}
    routing -->|no| r404["404"]
    routing -->|yes| startlog["add_route_to_request_logs<br/>logs start request"]
    startlog --> auth{"Router dependencies,<br/>like verify_api_key"}
    auth -->|invalid key| r401["401"]
    auth -->|ok| params{"Validate request data,<br/>create DbSession"}
    params -->|invalid| r422["422"]
    params -->|valid| route["Route runs,<br/>calling services"]
    route -->|returns| success["Success response"]
    route -->|raise_api_error| apierror["Error response with<br/>the given status code"]
    route -->|unhandled exception| unhandled["Logs Unhandled exception,<br/>then end request"]
    unhandled --> r500(["500 sent"])
    r413 & r404 & r401 & r422 & success & apierror --> sent["Response sent"]
    sent --> closed["DB session closed,<br/>if one was opened"]
    closed --> endlog(["end request logged"])
```

### Responses and errors

Every response, including errors, uses the same format (`ApiResponseSchema` in
`src/api/schemas/response_schema.py`). Routes return the data in `data`, and errors
are listed in `errors`:

```json
{
    "errors": [
        {
            "type": "enum",
            "message": "Input should be 'USER' or 'ADMIN'",
            "field": "roles.0",
            "value": "NOPE"
        }
    ],
    "warnings": [],
    "message": "Validation error",
    "data": null,
    "status_code": 422
}
```

The error handlers in `src/api/error_handlers.py` convert errors to this format:

- **Invalid request data** returns a 422, with an entry in `errors` for each invalid field.
- **`raise_api_error(status_code, message)`** (in `src/api/route_utils.py`) can be called
  from anywhere during a request (routes, dependencies, or services) to stop processing
  and return an error response with that status code.
- **Any other exception** returns a 500. The request logging middleware logs it as
  `Unhandled exception` with the traceback, and it is logged again by the server.

## Authentication

Authentication is implemented as a FastAPI dependency, `verify_api_key` in
`api_key_auth.py`, which reads the API key from the `X-Auth` header. It is enabled
for a router or route by adding it as a dependency, for example
`APIRouter(dependencies=[Security(verify_api_key)])`, which also adds the
security scheme to the OpenAPI specification.

FastAPI runs the dependency before passing the request to the route handler. If the
key is missing or wrong, it returns a 401 and the route never runs. Otherwise it adds
`current_user.id` to the logs for the rest of the request.

## Authorization
n/a - Specific user authorization is not yet implemented for this API.

### Database diagram
n/a - Database diagrams are not yet available for this application.
