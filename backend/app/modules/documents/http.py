from urllib.parse import quote

from fastapi import Response, UploadFile

from app.core.errors import ValidationAppError


def file_response(data: bytes, filename: str, media_type: str, inline: bool) -> Response:
    disposition = "inline" if inline else "attachment"
    ascii_name = filename.encode("ascii", "ignore").decode() or "download"
    header = f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": header, "X-Content-Type-Options": "nosniff"},
    )


async def read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    data = await upload.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValidationAppError(
            "The file is too large", code="file_too_large", details={"max_bytes": max_bytes}
        )
    return data
