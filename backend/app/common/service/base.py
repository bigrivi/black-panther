from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any, Generic, TypeVar

from better_crud import Page, QuerySortDict, decide_should_paginate
from better_crud.service.sqlalchemy import SqlalchemyCrudService
from fastapi_pagination.ext.sqlalchemy import apaginate
from sqlalchemy import delete, false, func, or_, update
from sqlalchemy.future import select
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.orm.interfaces import ORMOption
from sqlalchemy.sql.elements import OperatorExpression
from sqlalchemy.sql.selectable import Select

from app.middleware.fastapi_sqlalchemy import db
from app.utils.datetime import now

ModelType = TypeVar("ModelType")

SORT_BY_KEY = "sort_by"
SORT_METHOD_KEY = "sort_method"
SORT = "sort"
OPTIONS_KEY = "options"
JOIN_KEY = "joins"
ALIASED_KEY = "aliased"
SELECT_KEY = "selects"
ORDER_KEY = "orders"
DISTINCTS_KEY = "distincts"
INCLUDE_EXPIRY_KEY = "include_expiry"

SOFT_DELETED_FIELD_KEY = "expiry_at"

#: Query parameters always arrive as strings. MySQL compares them leniently,
#: PostgreSQL rejects e.g. ``timestamp >= varchar``, so cast before comparing.
_SCALAR_COMPARISONS = frozenset({"$eq", "$ne", "$gt", "$gte", "$lt", "$lte"})
_RANGE_COMPARISONS = frozenset({"$between", "$notbetween"})
_SET_COMPARISONS = frozenset({"$in", "$notin"})


def _to_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _to_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes"}


def _caster_for(field) -> Callable[[str], Any] | None:
    """Return a string caster for the column behind ``field``, or ``None``."""
    try:
        python_type = field.type.python_type
    except (AttributeError, NotImplementedError):
        return None
    if python_type is datetime:
        return _to_datetime
    if python_type is bool:
        return _to_bool
    if python_type in (int, float):
        return python_type
    return None


class ServiceBase(Generic[ModelType], SqlalchemyCrudService[ModelType]):
    entity: object = NotImplementedError

    def __init__(self, entity: object, **kwargs):
        self.entity = entity
        super().__init__(entity)
        self.primary_key = entity.__mapper__.primary_key[0].name

    def coerce_primary_key(self, value: Any) -> Any:
        """Convert a path id to the primary key type.

        Path parameters arrive as text. MySQL compares ``'1'`` to a bigint
        leniently; PostgreSQL raises a driver error, so the detail, update and
        delete routes failed there. A value that cannot be parsed returns
        ``None``, which every caller treats as "not found".
        """
        if not isinstance(value, str):
            return value
        try:
            python_type = self.entity.__mapper__.primary_key[0].type.python_type
        except (AttributeError, NotImplementedError):
            return value
        if python_type not in (int, float):
            return value
        try:
            return python_type(value)
        except ValueError:
            return None

    async def get(
        self,
        id: int | str,
        options: Sequence[ORMOption] | None = None,
    ) -> ModelType:
        return await db.session.get(
            self.entity, self.coerce_primary_key(id), options=options
        )

    async def get_by_id(
        self,
        id: int | str,
        options: Sequence[ORMOption] | None = None,
    ) -> ModelType:
        return await self.get(id, options=options)

    async def _get(
        self,
        id: int | str,
        db_session: Any,
        options: Sequence[ORMOption] | None = None,
    ) -> ModelType:
        """BetterCRUD hook behind get/update/delete; coerces the path id."""
        return await super()._get(
            self.coerce_primary_key(id), db_session, options=options
        )

    async def crud_delete_many(self, request: Any, ids: list, **kwargs: Any) -> list:
        """BetterCRUD splits comma separated ids into strings; coerce them."""
        return await super().crud_delete_many(
            request, [self.coerce_primary_key(id) for id in ids], **kwargs
        )

    def build_query(
        self,
        search: dict | None = None,
        include_deleted: bool | None = False,
        soft_delete: bool | None = True,
        joins: list[InstrumentedAttribute] | None = None,
        options: Sequence[ORMOption] | None = None,
        sorts: list[QuerySortDict] | None = None,
        criterions: list[OperatorExpression] | None = None,
    ) -> Select[Any]:
        conds = []
        if criterions:
            conds = conds + criterions
        if search:
            conds = conds + self.create_search_condition(search)
        if self.entity_has_delete_column and soft_delete:
            if not include_deleted:
                conds.append(
                    or_(
                        getattr(self.entity, SOFT_DELETED_FIELD_KEY) > datetime.now(),
                        getattr(self.entity, SOFT_DELETED_FIELD_KEY) == None,  # noqa: E711 -- SQLAlchemy filter
                    )
                )
        stmt = select(self.entity)
        if joins and len(joins) > 0:
            for join_item in joins:
                if isinstance(join_item, tuple):
                    stmt = stmt.join(*join_item, isouter=True)
                else:
                    stmt = stmt.join(join_item, isouter=True)
        if options:
            stmt = stmt.options(*options)
        stmt = stmt.where(*conds)
        stmt = self.prepare_order(stmt, sorts)
        return stmt

    def build_query_expression(self, field, operator, value):
        """Coerce query-string values to the column type before comparing.

        Every value arrives as text. MySQL compares leniently; PostgreSQL
        rejects e.g. ``timestamp >= varchar``. ``$between`` and ``$in`` carry
        comma separated values, so they are built here rather than delegated.
        """
        caster = _caster_for(field)
        if caster is None or not isinstance(value, str):
            return super().build_query_expression(field, operator, value)
        try:
            if operator in _RANGE_COMPARISONS:
                low, high = (caster(part) for part in value.split(","))
                expr = field.between(low, high)
                return ~expr if operator == "$notbetween" else expr
            if operator in _SET_COMPARISONS:
                values = [caster(part) for part in value.split(",")]
                if operator == "$in":
                    return field.in_(values)
                return field.notin_(values)
            if operator in _SCALAR_COMPARISONS:
                return super().build_query_expression(field, operator, caster(value))
        except ValueError:
            # An unparsable filter matches nothing, instead of surfacing a
            # driver error the client cannot act on.
            return false()
        return super().build_query_expression(field, operator, value)

    async def get_list(
        self,
        criterions: list[OperatorExpression],
        *,
        search: dict | None = None,
        joins: list[Any] | None = None,
        options: Sequence[ORMOption] | None = None,
        sorts: list[QuerySortDict] = None,
        include_deleted: bool | None = False,
        populate_existing: bool | None = False,
    ) -> list[ModelType]:
        query = self.build_query(
            search=search,
            include_deleted=include_deleted,
            soft_delete=True,
            joins=joins,
            options=options,
            sorts=sorts,
            criterions=criterions,
        )
        if populate_existing:
            query = query.execution_options(populate_existing=True)
        result = await db.session.execute(query)
        return result.unique().scalars().all()

    async def get_paginated_list(
        self,
        criterions: list[OperatorExpression],
        *,
        search: dict | None = None,
        joins: list[Any] | None = None,
        options: Sequence[ORMOption] | None = None,
        sorts: list[QuerySortDict] = None,
        populate_existing: bool | None = False,
    ) -> Page[ModelType] | list[ModelType]:
        query = self.build_query(
            search=search,
            include_deleted=True,
            soft_delete=True,
            joins=joins,
            options=options,
            sorts=sorts,
            criterions=criterions,
        )
        if populate_existing:
            query = query.execution_options(populate_existing=True)
        if decide_should_paginate():
            return await apaginate(db.session, query)
        result = await db.session.execute(query)
        return result.unique().scalars().all()

    async def get_one(
        self,
        criterions: OperatorExpression | list[OperatorExpression],
        options: Sequence[ORMOption] | None = None,
        sorts: list[QuerySortDict] = None,
        include_deleted: bool | None = False,
        populate_existing: bool | None = False,
    ) -> ModelType:
        if not isinstance(criterions, list):
            criterions = [criterions]
        query = self.build_query(
            include_deleted=include_deleted,
            soft_delete=True,
            options=options,
            sorts=sorts,
            criterions=criterions,
        )
        if populate_existing:
            query = query.execution_options(populate_existing=True)
        result = await db.session.execute(query)
        return result.scalars().first()

    async def batch_disabled_status(self, id_list: list):
        await self.batch_update(
            {"valid_state": 0}, getattr(self.entity, self.primary_key).in_(id_list)
        )

    async def batch_enable_status(self, id_list: list):
        await self.batch_update(
            {"valid_state": 1}, getattr(self.entity, self.primary_key).in_(id_list)
        )

    async def batch_logic_delete(self, id_list: list):
        await self.batch_update(
            {"expiry_at": now()}, getattr(self.entity, self.primary_key).in_(id_list)
        )

    async def batch_logic_delete_from_stmt(self, stmt: list):
        await self.batch_update({"expiry_at": now()}, stmt)

    async def batch_delete(self, id_list: list):
        statement = delete(self.entity).where(
            getattr(self.entity, self.primary_key).in_(id_list)
        )
        await db.session.execute(statement)
        await db.session.commit()

    async def delete_many(self, stmt):
        if not isinstance(stmt, list):
            stmt = [stmt]
        statement = delete(self.entity).where(*stmt)
        await db.session.execute(statement)
        await db.session.commit()

    async def batch_update(self, values: dict, stmt):
        if not isinstance(stmt, list):
            stmt = [stmt]
        select = update(self.entity).where(*stmt).values(values)
        await db.session.execute(select)
        await db.session.commit()

    async def get_sum(self, stmt: list, field):
        query = select(func.sum(field)).where(*stmt)
        executed_res = await db.session.execute(query)
        count = executed_res.scalar()
        return count

    async def get_count(self, stmt: list, field):
        query = select(func.count(field)).where(*stmt)
        executed_res = await db.session.execute(query)
        count = executed_res.scalar()
        return count

    async def get_min(self, stmt: list, field):
        query = select(func.min(field)).where(*stmt)
        executed_res = await db.session.execute(query)
        return executed_res.scalar()

    async def get_max(self, stmt: list, field):
        query = select(func.max(field)).where(*stmt)
        executed_res = await db.session.execute(query)
        return executed_res.scalar()

    async def on_before_delete(self, entities: list[ModelType], **kwargs) -> None:
        """Record deletions that bypass the ORM unit of work (P4-8).

        BetterCRUD deletes with a Core ``DELETE``/``UPDATE``, which no session
        event sees, so the audit rows are written here instead — still inside
        the same transaction.
        """
        from app.modules.audit_log.collector import record_deletes

        await record_deletes(entities)

    async def delete(self, entity) -> None:
        await db.session.delete(entity)
        await db.session.flush()
        await db.session.commit()

    async def delete_by_id(self, id) -> None:
        entity = await self.get_by_id(id)
        await db.session.delete(entity)
        await db.session.flush()
        await db.session.commit()
