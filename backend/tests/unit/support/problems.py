from werkzeug.test import TestResponse


def assert_problem(response: TestResponse, status: int, problem_type: str) -> None:
    assert response.content_type == "application/problem+json"
    assert response.json is not None
    assert response.status_code == response.json["status"] == status
    assert response.json["type"] == problem_type
