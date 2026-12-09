from pydantic import BaseModel, ConfigDict


class RequestSchema(BaseModel):
    """
    Base class for schemas that are used to parse and validate request bodies.

    Unknown fields in a request are ignored which allows for easier adjustment
    as clients can send fields before the system parses them if needed.
    """

    model_config = ConfigDict(extra="ignore")


class ResponseSchema(BaseModel):
    """
    Base class for schemas that are used to serialize responses.

    from_attributes allows these schemas to be built from arbitrary objects
    like our ApiResponse dataclass or SQLAlchemy models rather than just dictionaries.
    """

    model_config = ConfigDict(from_attributes=True, extra="ignore")
