from httpx2 import Response


def assert_problem(response: Response, status: int, problem_type: str) -> None:
    assert response.headers["Content-Type"] == "application/problem+json"
    assert response.status_code == response.json()["status"] == status
    assert response.json()["type"] == problem_type
