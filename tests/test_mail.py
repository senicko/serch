"""Check that email sent over SMTP can be read back through Mailpit."""

import smtplib
from email.message import EmailMessage
from uuid import uuid4

from mailpit import delete_mail, inbox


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

    delete_mail(recipient)
    assert inbox(recipient) == []
