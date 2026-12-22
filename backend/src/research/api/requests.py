from flask import abort, request
from pydantic import BaseModel, ValidationError


def parse_body[T: BaseModel](model: type[T]) -> T:
    """Read the JSON body, or stop with a 4xx error that names the invalid fields."""
    try:
        return model.model_validate(request.get_json())
    except ValidationError as error:
        problems = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()]
        abort(422, "; ".join(problems))
