from pydantic import BaseModel, ConfigDict


class RequestSchema(BaseModel):
    """
    Base class for schemas that are used to parse and validate request bodies.

    Unknown fields in a request are rejected rather than silently ignored.
    """

    model_config = ConfigDict(extra="forbid")


class ResponseSchema(BaseModel):
    """
    Base class for schemas that are used to serialize responses.

    from_attributes allows these schemas to be built from arbitrary objects
    like SQLAlchemy models rather than just dictionaries.
    """

    model_config = ConfigDict(from_attributes=True, extra="ignore")
