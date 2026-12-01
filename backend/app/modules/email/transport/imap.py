import asyncio
import contextlib
import imaplib
import re
import ssl
from collections.abc import Callable
from datetime import datetime

from app.core.config import Settings
from app.modules.email.transport import mime
from app.modules.email.transport.base import (
    EmailTransportError,
    IncomingHeader,
    IncomingMessage,
    MailboxReader,
    MailServer,
    Security,
    mailbox_readers,
)

HEADER_FIELDS = "BODY.PEEK[HEADER.FIELDS (MESSAGE-ID IN-REPLY-TO REFERENCES FROM SUBJECT DATE)]"
UID_PATTERN = re.compile(rb"UID (\d+)")


@mailbox_readers.register("imap")
class ImapReader(MailboxReader):
    name = "imap"

    def __init__(self, timeout: int, body_max_chars: int) -> None:
        self._timeout = timeout
        self._max_chars = body_max_chars

    @classmethod
    def from_settings(cls, settings: Settings) -> "ImapReader":
        return cls(settings.EMAIL_TIMEOUT_SECONDS, settings.EMAIL_REPLY_BODY_MAX_CHARS)

    def _connect(self, server: MailServer) -> imaplib.IMAP4:
        try:
            if server.security == Security.SSL:
                client: imaplib.IMAP4 = imaplib.IMAP4_SSL(
                    server.host,
                    server.port,
                    ssl_context=ssl.create_default_context(),
                    timeout=self._timeout,
                )
            else:
                client = imaplib.IMAP4(server.host, server.port, timeout=self._timeout)
                if server.security == Security.STARTTLS:
                    client.starttls(ssl_context=ssl.create_default_context())
            client.login(server.username, server.password)
            return client
        except imaplib.IMAP4.error as exc:
            raise EmailTransportError(
                "The mail server rejected the username or app password"
            ) from exc
        except OSError as exc:
            raise EmailTransportError(
                f"Could not connect to {server.host}:{server.port}: {exc}"
            ) from exc

    def _verify(self, server: MailServer) -> None:
        client = self._connect(server)
        client.logout()

    def _fetch(
        self,
        server: MailServer,
        since: datetime,
        limit: int,
        wanted: Callable[[IncomingHeader], bool],
    ) -> list[IncomingMessage]:
        client = self._connect(server)
        try:
            client.select("INBOX", readonly=True)
            status, data = client.uid("search", "SINCE", since.strftime("%d-%b-%Y"))
            if status != "OK" or not data or not data[0]:
                return []
            uids = data[0].split()[-limit:]
            status, rows = client.uid("fetch", b",".join(uids).decode(), f"(UID {HEADER_FIELDS})")
            headers: list[IncomingHeader] = []
            for row in rows if status == "OK" else []:
                if isinstance(row, tuple) and len(row) == 2:
                    found = UID_PATTERN.search(row[0])
                    if found:
                        headers.append(mime.parse_header(found.group(1).decode(), row[1]))
            matches = [h for h in reversed(headers) if wanted(h)]
            messages: list[IncomingMessage] = []
            for header in matches:
                status, body_rows = client.uid("fetch", header.uid, "(BODY.PEEK[])")
                raw = (
                    next((r[1] for r in body_rows if isinstance(r, tuple) and len(r) == 2), b"")
                    if status == "OK"
                    else b""
                )
                messages.append(
                    IncomingMessage(header=header, body=mime.plain_body(raw, self._max_chars))
                )
            return messages
        except imaplib.IMAP4.error as exc:
            raise EmailTransportError(f"Reading the inbox failed: {exc}") from exc
        finally:
            with contextlib.suppress(imaplib.IMAP4.error, OSError):
                client.logout()

    async def verify(self, server: MailServer) -> None:
        await asyncio.to_thread(self._verify, server)

    async def fetch(
        self,
        server: MailServer,
        since: datetime,
        limit: int,
        wanted: Callable[[IncomingHeader], bool],
    ) -> list[IncomingMessage]:
        return await asyncio.to_thread(self._fetch, server, since, limit, wanted)
