"""Read and delete test emails through Mailpit's API."""

import json
from http.client import HTTPConnection
from typing import Any
from urllib.parse import urlencode


def call(method: str, path: str) -> bytes:
    connection = HTTPConnection("127.0.0.1", 8025, timeout=5)

    try:
        connection.request(method, path)
        response = connection.getresponse()
        assert response.status == 200

        return response.read()
    finally:
        connection.close()


def search(method: str, recipient: str) -> bytes:
    """Find, or delete, the messages sent to one recipient."""

    return call(method, "/api/v1/search?" + urlencode({"query": f'to:"{recipient}"'}))


def inbox(recipient: str) -> list[dict[str, Any]]:
    return json.loads(search("GET", recipient))["messages"]


def delete_mail(recipient: str) -> None:
    search("DELETE", recipient)


def read_mail(recipient: str) -> str:
    """Return the text of the newest message sent to one recipient."""

    message_id = inbox(recipient)[0]["ID"]

    return json.loads(call("GET", f"/api/v1/message/{message_id}"))["Text"]
