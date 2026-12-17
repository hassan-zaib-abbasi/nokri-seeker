from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from pydantic import BaseModel, Field

from app.core.auth import CurrentPrincipal
from app.core.config import Settings
from app.core.container import provide
from app.core.pagination import Page, PageParamsDep
from app.core.rate_limit import rate_limit
from app.modules.documents.http import file_response, read_limited
from app.modules.documents.public import DocumentKind, DocumentSort, DocumentView
from app.modules.documents.service import DocumentsService
from app.modules.documents.toolkit.models import ParsedDocument

router = APIRouter(prefix="/documents", tags=["documents"])

DocumentsDep = Annotated[DocumentsService, Depends(provide(DocumentsService))]
SettingsDep = Annotated[Settings, Depends(provide(Settings))]


class RenameRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ConvertRequest(BaseModel):
    target: str = Field(pattern=r"^[a-z0-9]{2,5}$")


class DocumentDetail(DocumentView):
    conversion_targets: list[str]


def _detail(service: DocumentsService, doc: DocumentView) -> DocumentDetail:
    return DocumentDetail(
        **doc.model_dump(), conversion_targets=service.conversion_targets(doc.extension)
    )


@router.post(
    "",
    response_model=DocumentView,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("RATE_LIMIT_UPLOAD"))],
)
async def upload_document(
    principal: CurrentPrincipal,
    documents: DocumentsDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File()],
    kind: Annotated[DocumentKind, Form()] = DocumentKind.OTHER,
    group_id: Annotated[str | None, Form()] = None,
) -> DocumentView:
    data = await read_limited(file, int(settings.UPLOAD_MAX_SIZE_MB * 1024 * 1024))
    return await documents.upload(principal.user_id, file.filename or "", data, kind, group_id)


@router.get("", response_model=Page[DocumentView])
async def list_documents(
    principal: CurrentPrincipal,
    documents: DocumentsDep,
    params: PageParamsDep,
    kind: Annotated[DocumentKind | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
    sort: Annotated[DocumentSort, Query()] = DocumentSort.UPDATED,
    order: Annotated[Literal["asc", "desc"], Query()] = "desc",
) -> Page[DocumentView]:
    return await documents.search(
        principal.user_id, kind, search, params, sort, descending=order == "desc"
    )


@router.get("/{document_id}", response_model=DocumentDetail)
async def get_document(
    document_id: str, principal: CurrentPrincipal, documents: DocumentsDep
) -> DocumentDetail:
    return _detail(documents, await documents.get(principal.user_id, document_id))


@router.get("/{document_id}/versions", response_model=list[DocumentView])
async def document_versions(
    document_id: str, principal: CurrentPrincipal, documents: DocumentsDep
) -> list[DocumentView]:
    return await documents.versions(principal.user_id, document_id)


@router.get("/{document_id}/content")
async def document_content(
    document_id: str,
    principal: CurrentPrincipal,
    documents: DocumentsDep,
    download: Annotated[bool, Query()] = False,
) -> Response:
    stored = await documents.get_file(principal.user_id, document_id)
    doc = stored.document
    return file_response(stored.data, f"{doc.name}.{doc.extension}", doc.mime, inline=not download)


@router.get("/{document_id}/parsed", response_model=ParsedDocument)
async def document_parsed(
    document_id: str, principal: CurrentPrincipal, documents: DocumentsDep
) -> ParsedDocument:
    return await documents.get_parsed(principal.user_id, document_id)


@router.patch("/{document_id}", response_model=DocumentView)
async def rename_document(
    document_id: str, body: RenameRequest, principal: CurrentPrincipal, documents: DocumentsDep
) -> DocumentView:
    return await documents.rename(principal.user_id, document_id, body.name)


@router.post("/{document_id}/convert", response_model=DocumentView, status_code=201)
async def convert_document(
    document_id: str, body: ConvertRequest, principal: CurrentPrincipal, documents: DocumentsDep
) -> DocumentView:
    return await documents.convert(principal.user_id, document_id, body.target)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: str,
    principal: CurrentPrincipal,
    documents: DocumentsDep,
    all_versions: Annotated[bool, Query()] = False,
) -> Response:
    if all_versions:
        await documents.delete_group(principal.user_id, document_id)
    else:
        await documents.delete_version(principal.user_id, document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
