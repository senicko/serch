from http import HTTPStatus

from flask import request
from pydantic import BaseModel, ValidationError

from serch.transport.http.problems import FieldError, Problem


def parse_body[T: BaseModel](model: type[T]) -> T:
    """
    Parse the JSON request body into `model`.

    Aborts with 415 if the body is not JSON or 400 if it is malformed.

    Raises:
        Problem: The body does not match `model`. Lists every invalid field.
    """

    try:
        return model.model_validate(request.get_json())
    except ValidationError as error:
        errors = [
            FieldError(detail=item["msg"], pointer=format_json_pointer(item["loc"]))
            for item in error.errors()
        ]

        raise Problem(
            HTTPStatus.UNPROCESSABLE_ENTITY,
            "invalid-request",
            "The request body is not valid",
            "Correct the listed fields and try again.",
            errors,
        ) from error


def format_json_pointer(location: tuple[int | str, ...]) -> str:
    """Return the RFC 6901 JSON Pointer of a field as a URI fragment."""

    parts = (str(part).replace("~", "~0").replace("/", "~1") for part in location)

    return "#" + "".join(f"/{part}" for part in parts)
