from dataclasses import dataclass
from email.message import EmailMessage

import aiosmtplib


@dataclass(frozen=True)
class SmtpMailer:
    """`Mailer` that sends over unencrypted, unauthenticated SMTP."""

    host: str
    port: int
    sender: str

    async def send(self, to: str, subject: str, text: str) -> None:
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = to
        message["Subject"] = subject
        message.set_content(text)

        await aiosmtplib.send(
            message, hostname=self.host, port=self.port, timeout=10, start_tls=False
        )
