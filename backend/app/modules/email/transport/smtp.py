import asyncio
import contextlib
import smtplib
import ssl

from app.core.config import Settings
from app.modules.email.transport import mime
from app.modules.email.transport.base import (
    EmailSender,
    EmailTransportError,
    MailServer,
    OutgoingMessage,
    Security,
    email_senders,
)


@email_senders.register("smtp")
class SmtpSender(EmailSender):
    name = "smtp"

    def __init__(self, timeout: int) -> None:
        self._timeout = timeout

    @classmethod
    def from_settings(cls, settings: Settings) -> "SmtpSender":
        return cls(settings.EMAIL_TIMEOUT_SECONDS)

    def _connect(self, server: MailServer) -> smtplib.SMTP:
        context = ssl.create_default_context()
        try:
            if server.security == Security.SSL:
                client: smtplib.SMTP = smtplib.SMTP_SSL(
                    server.host, server.port, timeout=self._timeout, context=context
                )
            else:
                client = smtplib.SMTP(server.host, server.port, timeout=self._timeout)
                if server.security == Security.STARTTLS:
                    client.starttls(context=context)
            client.login(server.username, server.password)
            return client
        except smtplib.SMTPAuthenticationError as exc:
            raise EmailTransportError("The server rejected the username or app password") from exc
        except (smtplib.SMTPException, OSError) as exc:
            raise EmailTransportError(
                f"Could not connect to {server.host}:{server.port}: {exc}"
            ) from exc

    def _verify(self, server: MailServer) -> None:
        self._connect(server).quit()

    def _send(self, server: MailServer, message: OutgoingMessage) -> None:
        client = self._connect(server)
        try:
            client.send_message(mime.build(message))
        except smtplib.SMTPException as exc:
            raise EmailTransportError(f"The server refused the message: {exc}") from exc
        finally:
            with contextlib.suppress(smtplib.SMTPException):
                client.quit()

    async def verify(self, server: MailServer) -> None:
        await asyncio.to_thread(self._verify, server)

    async def send(self, server: MailServer, message: OutgoingMessage) -> None:
        await asyncio.to_thread(self._send, server, message)
