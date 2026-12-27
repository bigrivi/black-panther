from sqlmodel import BIGINT, Field, SQLModel


class RoleActionLink(SQLModel, table=True):
    __tablename__ = "role_action_link"
    id: int = Field(
        sa_type=BIGINT,
        primary_key=True,
        index=True,
        nullable=False,
    )
    role_id: int | None = Field(default=None, sa_type=BIGINT, foreign_key="role.id")
    action_id: int | None = Field(default=None, sa_type=BIGINT, foreign_key="action.id")
