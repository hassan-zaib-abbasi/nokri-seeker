from dataclasses import dataclass, field

from pydantic import BaseModel


class Section(BaseModel):
    heading: str | None
    content: str


class ParsedDocument(BaseModel):
    text: str
    pages: int
    sections: list[Section]
    tables: list[list[list[str]]]
    ocr_used: bool = False


@dataclass(frozen=True)
class Line:
    text: str
    heading_hint: bool = False


@dataclass(frozen=True)
class ReaderOptions:
    known_headings: frozenset[str]
    ocr_enabled: bool
    ocr_command: str
    ocr_languages: str
    ocr_min_chars_per_page: int
    ocr_dpi: int


@dataclass(frozen=True)
class TemplateSource:
    engine: str
    body: str | None = None
    docx_bytes: bytes | None = None
    variables: dict[str, object] = field(default_factory=dict)


class DocumentFormatError(Exception):
    pass
