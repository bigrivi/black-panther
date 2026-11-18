import os
from urllib.parse import quote

from better_crud import crud
from fastapi import APIRouter, Depends, File, Path, Request, UploadFile
from fastapi.responses import StreamingResponse

from app.common.response import ResponseModel, response_base
from app.common.security import DependsJwtAuth, DependsRBAC, RequestPermission
from app.exception.errors import NotFoundError
from app.extensions.file_storage import get_local_attachment_file_path
from app.modules.operation_log.decorator import operation_log
from app.modules.operation_log.enums import OperationType

from .models import AttachmentFilePublic
from .service import AttachmentFileService

router = APIRouter()


@crud(
    router,
    feature="attachment_file",
    routes={"only": ["get_many", "get_one"]},
    serialize={"base": AttachmentFilePublic},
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
        if not attachment:
            raise NotFoundError()
        file_path = get_local_attachment_file_path(attachment.path)
        mime_type = attachment.mime_type

        def iterfile():
            with open(file_path, mode="rb") as file_like:
                yield from file_like

        content_disposition_filename = quote(attachment.name)
        headers = {
            "Content-Disposition": 'attachment; filename="'
            + content_disposition_filename
            + '"',
            "content-type": mime_type,
        }
        try:
            os.stat(file_path)
        except FileNotFoundError:
            raise NotFoundError(msg="File not found")
        return StreamingResponse(iterfile(), headers=headers, media_type=mime_type)
