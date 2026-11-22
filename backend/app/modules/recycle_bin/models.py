"""Response models for the recycle bin (P5-4)."""

from sqlmodel import SQLModel


class RecycleFailure(SQLModel):
    id: int | str
    code: str
    message: str


class RestoreResult(SQLModel):
    restored: list[int | str]
    failed: list[RecycleFailure]


class PurgeResult(SQLModel):
    purged: list[int | str]
    failed: list[RecycleFailure]


__all__ = ["PurgeResult", "RecycleFailure", "RestoreResult"]
