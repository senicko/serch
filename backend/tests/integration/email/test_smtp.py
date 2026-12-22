from uuid import uuid4

from serch.infrastructure.email.smtp import SmtpMailer
from tests.integration.support.mailpit import delete_mail, inbox, read_mail


def test_mailer_delivers_a_plain_text_email() -> None:
    recipient = f"{uuid4()}@example.com"
    mailer = SmtpMailer("127.0.0.1", 1025, "serch@example.com")

    mailer.send(recipient, "Your login code", "Hello")

    assert [mail["Subject"] for mail in inbox(recipient)] == ["Your login code"]
    assert read_mail(recipient).strip() == "Hello"
    delete_mail(recipient)
