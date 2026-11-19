from better_crud import crud
from fastapi import APIRouter, Depends, File, Path, Request, UploadFile
from fastapi.responses import StreamingResponse

from app.common.response import ResponseModel, response_base
from app.common.security import DependsJwtAuth, DependsRBAC, RequestPermission
from app.exception.errors import NotFoundError
from app.extensions.file_storage import content_disposition, get_storage, iter_chunks
from app.modules.operation_log.decorator import operation_log
from app.modules.operation_log.enums import OperationType

from .models import AttachmentFilePublic
from .service import AttachmentFileService

router = APIRouter()

#: Content types the browser may render in place. Anything else (notably
#: ``text/html`` and ``image/svg+xml``) is served as a download so a stored
#: file cannot run script against this origin.
INLINE_MIME_TYPES = frozenset(
    {
        "application/pdf",
        "image/bmp",
        "image/gif",
        "image/jpeg",
        "image/png",
        "image/webp",
    }
)


@crud(
    router,
    feature="attachment_file",
    routes={"only": ["get_many", "get_one", "delete_many"]},
    serialize={"base": AttachmentFilePublic},
    query={
        "joins": {"author": {"select": True}},
        "sort": [{"field": "created_at", "sort": "DESC"}],
    },
)
class AttachmentFileController:
    service: AttachmentFileService = Depends(AttachmentFileService)

    @router.post(
        "/upload",
        dependencies=[
            DependsJwtAuth,
            Depends(RequestPermission("attachment_file:upload")),
            DependsRBAC,
        ],
        response_model=ResponseModel[AttachmentFilePublic],
    )
    @operation_log("上传附件", OperationType.CREATE)
    async def upload_file(self, request: Request, file: UploadFile = File(...)):
        attachment_file = await self.service.upload(file)
        return response_base.success(data=attachment_file)

    @router.get(
        "/{id}/download",
        dependencies=[
            DependsJwtAuth,
            Depends(RequestPermission("attachment_file:download")),
            DependsRBAC,
        ],
    )
    async def download(self, request: Request, id: int = Path(...)):
        attachment = await self.service.get_by_id(id)
        if not attachment or not attachment.path:
            raise NotFoundError()
        storage = get_storage()
        if not storage.exists(attachment.path):
            raise NotFoundError(msg="File not found")

        mime_type = attachment.mime_type or "application/octet-stream"
        headers = {
            "Content-Disposition": content_disposition(
                attachment.name, inline=mime_type in INLINE_MIME_TYPES
            ),
            # A stored file must never be sniffed into something executable.
            "X-Content-Type-Options": "nosniff",
        }
        return StreamingResponse(
            iter_chunks(storage.open(attachment.path)),
            headers=headers,
            media_type=mime_type,
        )
