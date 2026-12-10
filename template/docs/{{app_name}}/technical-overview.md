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

- TODO - redo this

## Authentication

Authentication is implemented as a FastAPI dependency, `verify_api_key` in
`api_key_auth.py`, which reads the API key from the `X-Auth` header. It is enabled
for a router or route by adding it as a dependency, for example
`APIRouter(dependencies=[Security(verify_api_key)])`, which also adds the
security scheme to the OpenAPI specification.

FastAPI runs the dependency before passing the request to the route handler.

## Authorization
n/a - Specific user authorization is not yet implemented for this API.

### Database diagram
n/a - Database diagrams are not yet available for this application.
