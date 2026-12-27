from datetime import datetime

from sqlmodel import BIGINT, Field, Relationship, SQLModel

from app.common.model import BaseMixin
from app.common.model.types import BoolDefault
from app.modules.user.models import User


class AttachmentAuthor(SQLModel):
    """The uploader, trimmed to what the list page shows."""

    id: int | None
    user_name: str | None = None
    login_name: str | None = None


class AttachmentFileBase(SQLModel):
    name: str = None
    size: int | None = None
    extension: str | None = None
    mime_type: str | None = None
    #: Logical storage key (``20261119/<uuid>.png``), never an absolute path.
    path: str | None = None
    author_id: int | None = Field(default=None, sa_type=BIGINT, foreign_key="user.id")
    is_used: bool | None = Field(
        default=False, sa_column_kwargs={"server_default": BoolDefault(False)}
    )


class AttachmentFile(AttachmentFileBase, BaseMixin, table=True):
    __tablename__ = "attachment_file"

    # ``user.avatar_id`` also points here, so the join needs an explicit key.
    author: User | None = Relationship(
        sa_relationship_kwargs={
            "lazy": "noload",
            "foreign_keys": "[AttachmentFile.author_id]",
        }
    )


class AttachmentFilePublic(AttachmentFileBase):
    id: int | None
    created_at: datetime | None = None
    author: AttachmentAuthor | None = None
