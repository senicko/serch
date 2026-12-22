from flask import abort, request
from pydantic import BaseModel, ValidationError


def parse_body[T: BaseModel](model: type[T]) -> T:
    """
    Parse the JSON request body into `model`.

    Aborts with 415 if the body is not JSON, 400 if it is malformed, or 422 if it is invalid.
    """

    try:
        return model.model_validate(request.get_json())
    except ValidationError as error:
        problems = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()]
        abort(422, "; ".join(problems))
