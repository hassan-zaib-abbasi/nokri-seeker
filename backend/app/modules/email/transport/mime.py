import email.utils
import re
from email import policy
from email.message import EmailMessage, Message
from email.parser import BytesParser

from app.modules.email.transport.base import IncomingHeader, OutgoingMessage


def build(message: OutgoingMessage) -> EmailMessage:
    mail = EmailMessage()
    mail["From"] = email.utils.formataddr((message.from_name, message.from_address))
    mail["To"] = ", ".join(email.utils.formataddr(pair) for pair in message.to)
    if message.cc:
        mail["Cc"] = ", ".join(email.utils.formataddr(pair) for pair in message.cc)
    mail["Subject"] = message.subject
    mail["Date"] = email.utils.formatdate(localtime=True)
    mail["Message-ID"] = message.message_id
    if message.in_reply_to:
        mail["In-Reply-To"] = message.in_reply_to
    if message.references:
        mail["References"] = " ".join(message.references)
    mail.set_content(message.body)
    for item in message.attachments:
        maintype, _, subtype = item.mime.partition("/")
        mail.add_attachment(
            item.data, maintype=maintype, subtype=subtype or "octet-stream", filename=item.filename
        )
    return mail


def _ids(value: str | None) -> list[str]:
    return [part for part in (value or "").split() if part.startswith("<")]


def parse_header(uid: str, raw: bytes) -> IncomingHeader:
    msg = BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)
    name, address = email.utils.parseaddr(str(msg.get("From", "")))
    try:
        date = email.utils.parsedate_to_datetime(str(msg["Date"])) if msg["Date"] else None
    except (TypeError, ValueError):
        date = None
    return IncomingHeader(
        uid=uid,
        message_id=(str(msg["Message-ID"]).strip() or None) if msg["Message-ID"] else None,
        in_reply_to=(str(msg["In-Reply-To"]).strip() or None) if msg["In-Reply-To"] else None,
        references=_ids(str(msg["References"]) if msg["References"] else None),
        from_address=address.lower(),
        from_name=name,
        subject=str(msg.get("Subject", "")),
        date=date,
    )


def _text_of(part: Message) -> str:
    payload = part.get_payload(decode=True)
    if not isinstance(payload, bytes):
        return ""
    return payload.decode(part.get_content_charset() or "utf-8", errors="replace")


def plain_body(raw: bytes, max_chars: int) -> str:
    """The reply text without quoted history; plain part preferred over HTML."""
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    parts = list(msg.walk()) if msg.is_multipart() else [msg]
    plain = next((p for p in parts if p.get_content_type() == "text/plain"), None)
    if plain is not None:
        text = _text_of(plain)
    else:
        html = next((p for p in parts if p.get_content_type() == "text/html"), None)

        text = re.sub(r"<[^>]+>", " ", _text_of(html)) if html is not None else ""
    lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(">") or (stripped.startswith("On ") and stripped.endswith("wrote:")):
            break
        lines.append(line)
    return "\n".join(lines).strip()[:max_chars]
