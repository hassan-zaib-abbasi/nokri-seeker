from datetime import datetime
from enum import Enum

from pydantic import BaseModel, EmailStr, Field

from app.modules.email.transport.base import Security


class Preset(BaseModel):
    key: str
    name: str
    smtp_host: str
    smtp_port: int
    smtp_security: Security
    imap_host: str
    imap_port: int
    help: str


class AccountInput(BaseModel):
    preset: str = Field(max_length=40)
    from_name: str = Field(min_length=1, max_length=120)
    from_address: EmailStr
    username: str = Field(min_length=1, max_length=200)
    password: str | None = Field(default=None, max_length=500)
    smtp_host: str = Field(min_length=1, max_length=200)
    smtp_port: int = Field(gt=0, lt=65536)
    smtp_security: Security
    imap_enabled: bool = True
    imap_host: str | None = Field(default=None, max_length=200)
    imap_port: int | None = Field(default=None, gt=0, lt=65536)
    signature: str | None = Field(default=None, max_length=2000)


class AccountView(BaseModel):
    preset: str
    from_name: str
    from_address: str
    username: str
    has_password: bool
    smtp_host: str
    smtp_port: int
    smtp_security: Security
    imap_enabled: bool
    imap_host: str | None
    imap_port: int | None
    signature: str | None
    verified_at: datetime | None
    updated_at: datetime


class ConnectionCheck(BaseModel):
    smtp: str
    imap: str
    smtp_error: str | None = None
    imap_error: str | None = None
    test_email_sent: bool = False


class EmailKind(str, Enum):
    APPLICATION = "application"
    FOLLOW_UP = "follow_up"
    REPLY = "reply"
    TEST = "test"
    OTHER = "other"


class Direction(str, Enum):
    OUT = "out"
    IN = "in"


class MessageStatus(str, Enum):
    DRAFT = "draft"
    SENT = "sent"
    FAILED = "failed"
    RECEIVED = "received"


class Recipient(BaseModel):
    name: str = Field(default="", max_length=120)
    email: EmailStr


class MessageInput(BaseModel):
    application_id: str | None = None
    kind: EmailKind = EmailKind.APPLICATION
    to: list[Recipient] = Field(default=[], max_length=10)
    cc: list[Recipient] = Field(default=[], max_length=10)
    subject: str = Field(default="", max_length=300)
    body: str = Field(default="", max_length=20000)
    attachment_ids: list[str] = Field(default=[], max_length=5)


class MessageUpdate(BaseModel):
    to: list[Recipient] | None = Field(default=None, max_length=10)
    cc: list[Recipient] | None = Field(default=None, max_length=10)
    subject: str | None = Field(default=None, max_length=300)
    body: str | None = Field(default=None, max_length=20000)
    attachment_ids: list[str] | None = Field(default=None, max_length=5)


class Issue(BaseModel):
    severity: str
    code: str
    message: str
    text: str | None = None


class MessageView(BaseModel):
    id: str
    application_id: str | None
    kind: EmailKind
    direction: Direction
    status: MessageStatus
    from_name: str
    from_address: str
    to: list[Recipient]
    cc: list[Recipient]
    subject: str
    body: str
    attachment_ids: list[str]
    message_id: str | None
    in_reply_to: str | None
    issues: list[Issue]
    error: str | None
    sent_at: datetime | None
    received_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DraftRequest(BaseModel):
    application_id: str
    kind: EmailKind = EmailKind.APPLICATION
    recipient: Recipient | None = None
    instructions: str | None = Field(default=None, max_length=1000)


class SendRequest(BaseModel):
    confirm: bool = Field(
        description="Must be true: the user explicitly approved sending this email"
    )


class EmailDraftOutput(BaseModel):
    subject: str = Field(description="Short, specific subject line")
    body: str = Field(description="Plain-text email body without the signature")


class ReplyCheckResult(BaseModel):
    checked: int
    new_replies: int
    applications: list[str]
