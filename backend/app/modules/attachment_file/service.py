import os
from datetime import datetime

from fastapi import UploadFile

from app.common.service.base import ServiceBase
from app.config.settings import settings
from app.exception import errors
from app.extensions import logger
from app.extensions.file_storage import get_storage, safe_download_name
from app.middleware.fastapi_sqlalchemy import db
from app.modules.user import get_current_user
from app.utils.common import hum_convert

from .models import AttachmentFile


class AttachmentFileService(ServiceBase[AttachmentFile]):
    def __init__(self):
        super().__init__(AttachmentFile)

    async def upload(self, file: UploadFile):
        """Validate and store one uploaded file.

        The stored name is generated server side; the client's file name is
        only kept for display and download.

        Raises:
            BadRequestError: When the size, extension or MIME type is not
                allowed, or the file is empty.
        """
        name = safe_download_name(file.filename)
        extension = os.path.splitext(name)[-1][1:].lower()
        if extension not in settings.ATTACHMENT_ALLOWED_EXTENSIONS:
            raise errors.BadRequestError(msg=f"File type .{extension} is not allowed")
        mime_type = (file.content_type or "").split(";")[0].strip().lower()
        if mime_type not in settings.ATTACHMENT_ALLOWED_MIME_TYPES:
            raise errors.BadRequestError(msg=f"Content type {mime_type} is not allowed")

        limit_size = settings.ATTACHMENT_UPLOAD_FILE_SIZE_LIMIT
        # One byte past the limit is enough to reject without buffering it all.
        file_contents = await file.read(limit_size + 1)
        if len(file_contents) > limit_size:
            raise errors.BadRequestError(
                msg=f"Uploaded file size exceeds system limit {hum_convert(limit_size)}"
            )
        if not file_contents:
            raise errors.BadRequestError(msg="The uploaded file is empty")

        path = await get_storage().save(file_contents, extension)
        attachment = AttachmentFile(
            name=name,
            size=len(file_contents),
            extension=extension,
            mime_type=mime_type,
            path=path,
            author_id=get_current_user().id,
        )
        db.session.add(attachment)
        await db.session.commit()
        return attachment

    async def on_after_delete(self, entities, background_tasks=None) -> None:
        """Drop the stored objects of deleted rows.

        BetterCRUD deletes the rows itself, so the storage cleanup hangs here.
        A failure is logged instead of raised: the row is already gone and an
        orphaned object must not turn a successful delete into an error.
        """
        storage = get_storage()
        for entity in entities:
            if not entity.path:
                continue
            try:
                await storage.delete(entity.path)
            except Exception as exc:  # noqa: BLE001 -- one bad key must not stop the rest
                logger.error(f"failed to delete stored object {entity.path}: {exc}")

    async def used_attachment(self, attachment_id: int, auto_commit: bool = False):
        if not attachment_id:
            return
        attachemnt = await self.get_by_id(attachment_id)
        if not attachemnt:
            return
        attachemnt.is_used = True
        db.session.add(attachemnt)
        if auto_commit:
            await db.session.commit()

    async def discard_attachment(self, attachment_id: int, auto_commit: bool = False):
        if not attachment_id:
            return
        attachemnt = await self.get_by_id(attachment_id)
        if not attachemnt:
            return
        attachemnt.is_used = False
        db.session.add(attachemnt)
        if auto_commit:
            await db.session.commit()

    async def clear_un_used_attachment(self):
        logger.debug("clear unused attachment")
        storage = get_storage()
        async with db():
            unused_attachments = await self.get_list(
                [AttachmentFile.is_used == False]  # noqa: E712 -- SQLAlchemy filter
            )
            remove_ids = []
            for unused_attachment in unused_attachments:
                delta = datetime.now() - unused_attachment.created_at
                is_expired = delta.days > settings.ATTACHMENT_UPLOAD_FILE_EXPIRED_DAYS
                if is_expired:
                    await storage.delete(unused_attachment.path)
                    remove_ids.append(unused_attachment.id)
                    logger.warning(f"remove attachment file {unused_attachment.path}")
            if len(remove_ids) > 0:
                await self.batch_logic_delete(remove_ids)


attachment_file_service = AttachmentFileService()
