import io
import re
import unicodedata
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import PurePath

from app.core.errors import ValidationAppError

MIME_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain",
    "md": "text/markdown",
    "html": "text/html",
}

UNSAFE_CHARS = re.compile(r"[^\w\s().,-]")


def _is_pdf(data: bytes) -> bool:
    return data.startswith(b"%PDF-")


def _is_docx(data: bytes) -> bool:
    if not data.startswith(b"PK\x03\x04"):
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return "word/document.xml" in archive.namelist()
    except zipfile.BadZipFile:
        return False


def _is_utf8_text(data: bytes) -> bool:
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return b"\x00" not in data


SIGNATURES: dict[str, Callable[[bytes], bool]] = {
    "pdf": _is_pdf,
    "docx": _is_docx,
    "txt": _is_utf8_text,
    "md": _is_utf8_text,
}


@dataclass(frozen=True)
class UploadRules:
    allowed_extensions: frozenset[str]
    max_bytes: int
    max_name_length: int


def sanitize_filename(raw: str, max_length: int) -> str:
    name = PurePath(raw.replace("\\", "/")).name
    name = unicodedata.normalize("NFKC", name)
    name = "".join(ch for ch in name if unicodedata.category(ch)[0] != "C")
    name = UNSAFE_CHARS.sub("_", name).strip(" .")
    return name[:max_length] or "document"


def split_extension(filename: str) -> tuple[str, str]:
    stem, dot, extension = filename.rpartition(".")
    if not dot or not stem:
        raise ValidationAppError("File must have an extension", code="missing_extension")
    return stem, extension.lower()


def validate_upload(filename: str, data: bytes, rules: UploadRules) -> tuple[str, str]:
    """Returns (display name without extension, extension) or raises a validation error."""
    safe = sanitize_filename(filename, rules.max_name_length)
    stem, extension = split_extension(safe)
    if extension not in rules.allowed_extensions:
        raise ValidationAppError(
            "This file type is not allowed",
            code="file_type_not_allowed",
            details={"allowed": sorted(rules.allowed_extensions)},
        )
    if not data:
        raise ValidationAppError("The file is empty", code="empty_file")
    if len(data) > rules.max_bytes:
        raise ValidationAppError(
            "The file is too large",
            code="file_too_large",
            details={"max_bytes": rules.max_bytes},
        )
    check = SIGNATURES.get(extension)
    if check is None or not check(data):
        raise ValidationAppError(
            "The file content does not match its extension", code="file_content_mismatch"
        )
    return stem, extension
