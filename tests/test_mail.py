"""Check that email sent over SMTP can be read back through Mailpit."""

import json
import smtplib
from email.message import EmailMessage
from http.client import HTTPConnection
from typing import Any
from urllib.parse import urlencode
from uuid import uuid4


def mailpit(method: str, recipient: str) -> bytes:
    """Search for, or delete, the messages sent to one recipient."""
    connection = HTTPConnection("127.0.0.1", 8025, timeout=5)
    try:
        query = urlencode({"query": f'to:"{recipient}"'})
        connection.request(method, f"/api/v1/search?{query}")
        response = connection.getresponse()
        assert response.status == 200
        return response.read()
    finally:
        connection.close()


def inbox(recipient: str) -> list[dict[str, Any]]:
    return json.loads(mailpit("GET", recipient))["messages"]


def test_sent_email_arrives_in_mailpit() -> None:
    recipient = f"{uuid4()}@example.com"
    message = EmailMessage()
    message["From"] = "research@example.com"
    message["To"] = recipient
    message["Subject"] = "Confirm your account"
    message.set_content("Hello")

    with smtplib.SMTP("127.0.0.1", 1025, timeout=5) as smtp:
        smtp.send_message(message)

    assert [mail["Subject"] for mail in inbox(recipient)] == ["Confirm your account"]

    mailpit("DELETE", recipient)
    assert inbox(recipient) == []
