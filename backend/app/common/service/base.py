from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any, Generic, Literal, TypeVar, cast

from better_crud import Page, QuerySortDict, decide_should_paginate
from better_crud.exceptions import InvalidFieldException
from better_crud.service.sqlalchemy import SqlalchemyCrudService
from fastapi import Request
from fastapi_pagination.ext.sqlalchemy import apaginate
from sqlalchemy import delete, false, func, inspect, or_, update
from sqlalchemy.future import select
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.orm.interfaces import ORMOption
from sqlalchemy.sql.elements import ColumnElement, OperatorExpression
from sqlalchemy.sql.selectable import Select

from app.common.security.data_scope import (
    data_scope_condition,
    effective_data_scopes,
)
from app.config.settings import settings
from app.modules.custom_field.schema import (
    INVALID_TYPE,
    CustomFieldError,
    CustomFieldValidationError,
)
from app.modules.custom_field.query import CustomFieldRef
from app.modules.custom_field.registry import custom_field_registry
from app.modules.custom_field.validation import validate_values
from app.modules.custom_field.visibility import visible_keys
from app.middleware.fastapi_sqlalchemy import db
from app.middleware.request_context import get_request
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
        # Populated by preload_custom_query_access(); None means "not loaded
        # for this request", which denies every custom_data.* filter/sort.
        self._cf_filter_keys: set[str] | None = None
        self._cf_sort_keys: set[str] | None = None

    async def preload_custom_query_access(self) -> None:
        """Warm the definition cache and the per-user filter/sort key sets.

        BetterCRUD builds list queries synchronously, so the async callers
        (``crud_get_many`` and the ``get_*`` helpers below) load the sets
        before any ``custom_data.<key>`` field is resolved.
        """
        entity_id = getattr(self.entity, "__custom_fields_entity__", None)
        if entity_id is None:
            return
        request = get_request()
        user = getattr(request, "user", None) if request is not None else None
        self._cf_filter_keys = await visible_keys(entity_id, user, "filter")
        self._cf_sort_keys = await visible_keys(entity_id, user, "sort")

    def _custom_definition(self, key: str):
        """The cached active definition for ``key``, if the cache is warm."""
        entity_id = getattr(self.entity, "__custom_fields_entity__", None)
        if entity_id is None:
            return None
        for definition in custom_field_registry.cached_defs(entity_id) or []:
            if definition.key == key:
                return definition
        return None

    def _custom_ref(
        self, field: str, *, mode: Literal["filter", "sort"]
    ) -> CustomFieldRef:
        """Resolve ``custom_data.<key>`` for ``mode`` or reject the field."""
        key = field.removeprefix("custom_data.")
        allowed = self._cf_filter_keys if mode == "filter" else self._cf_sort_keys
        definition = self._custom_definition(key)
        if (
            definition is None
            or allowed is None
            or key not in allowed
            or key.lower() in self._query_denylist(self.entity)
        ):
            raise InvalidFieldException(field)
        return CustomFieldRef(self.entity, definition)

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

    def scope_condition(self) -> ColumnElement[bool] | None:
        """The row filter for the caller's data scope (P4-7).

        Models opt in by mixing in ``OwnedMixin``. Outside a request (internal
        service calls) the result is ``None``: the caller owns the check, and
        ``get()`` must stay usable for login and log backfill.
        """
        if not getattr(self.entity, "__data_scope__", False):
            return None
        return data_scope_condition(
            self.entity,
            get_request(),
            owner_field=getattr(
                self.entity, "__data_scope_owner_field__", "created_by"
            ),
        )

    def _build_query(self, *args: Any, **kwargs: Any) -> Select[Any]:
        """BetterCRUD's list query plus the data scope condition."""
        stmt = cast(Select[Any], super()._build_query(*args, **kwargs))
        condition = self.scope_condition()
        return stmt if condition is None else stmt.where(condition)

    async def _get(
        self,
        id: int | str,
        db_session: Any,
        options: Sequence[ORMOption] | None = None,
    ) -> ModelType:
        """BetterCRUD hook behind detail/update/delete/recover (P4-7).

        Coerces the path id and applies the data scope, so an out-of-scope row
        is indistinguishable from a missing one (both 404).
        """
        id = self.coerce_primary_key(id)
        conditions = [getattr(self.entity, self.primary_key) == id]
        condition = self.scope_condition()
        if condition is not None:
            conditions.append(condition)
        # Deleted rows belong to the recycle bin, never to a detail response.
        if hasattr(self.entity, "expiry_at"):
            conditions.append(
                or_(self.entity.expiry_at.is_(None), self.entity.expiry_at > now())
            )
        stmt = (
            select(self.entity)
            .where(*conditions)
            .execution_options(populate_existing=True)
        )
        if options:
            stmt = stmt.options(*options)
        result = await db_session.execute(stmt)
        return result.unique().scalars().first()

    async def crud_delete_many(self, request: Any, ids: list, **kwargs: Any) -> list:
        """BetterCRUD splits comma separated ids into strings; coerce them."""
        return await super().crud_delete_many(
            request, [self.coerce_primary_key(id) for id in ids], **kwargs
        )

    def _ownership_stamp(self, request: Request | None) -> dict[str, Any] | None:
        """Owner columns to overwrite on create (P4-7).

        The body never decides who owns a row: the owner column is always the
        caller, and without the ``ALL`` scope the department is forced to the
        caller's own department.
        """
        if request is None or not getattr(self.entity, "__data_scope__", False):
            return None
        user = getattr(request, "user", None)
        if user is None or getattr(user, "id", None) is None:
            return None
        stamp: dict[str, Any] = {}
        owner_field = getattr(self.entity, "__data_scope_owner_field__", "created_by")
        if hasattr(self.entity, owner_field):
            stamp[owner_field] = user.id
        if (
            hasattr(self.entity, "department_id")
            and effective_data_scopes(user) is not None
        ):
            stamp["department_id"] = getattr(user, "department_id", None)
        return stamp

    async def apply_custom_data(
        self,
        model: Any,
        entity: ModelType | None = None,
        *,
        mode: Literal["create", "update"],
    ) -> dict[str, Any] | None:
        """Validate ``model.custom_data`` and return the value to persist.

        Entities opt in with ``__custom_fields_entity__``. Sending
        ``custom_data`` to any other entity is rejected instead of dropped.

        Args:
            model: The create/update payload.
            entity: The stored row for updates; the row is locked so two
                requests changing different keys merge instead of losing one.
            mode: ``create`` applies defaults and enforces required fields;
                ``update`` shallow merges and treats ``None`` as "remove key".

        Returns:
            ``{"custom_data": ...}`` for the caller's ``extra_data``, or
            ``None`` when the entity has no custom fields.

        Raises:
            CustomFieldValidationError: The payload is invalid, or the entity
                does not accept custom fields at all.
        """
        entity_id = getattr(self.entity, "__custom_fields_entity__", None)
        sent = "custom_data" in getattr(model, "model_fields_set", set())
        if entity_id is None:
            if sent and getattr(model, "custom_data", None) is not None:
                raise CustomFieldValidationError(
                    [
                        CustomFieldError(
                            INVALID_TYPE,
                            "custom_data",
                            f"{self.entity.__name__} does not accept custom fields",
                        )
                    ]
                )
            return None
        if mode == "update":
            if not sent:
                return None
            existing = await self._lock_custom_data(entity)
        else:
            existing = None

        request = get_request()
        user = getattr(request, "user", None) if request is not None else None
        values = await validate_values(
            entity_id,
            getattr(model, "custom_data", None),
            mode=mode,
            user=user,
            existing=existing,
        )
        return {"custom_data": values}

    async def _lock_custom_data(self, entity: ModelType) -> dict[str, Any]:
        """Lock the row and return the freshest ``custom_data``.

        BetterCRUD loads the entity before this hook runs; ``populate_existing``
        makes the locking read refill the identity map so the merge sees values
        committed by a concurrent request.
        """
        statement = (
            select(self.entity)
            .where(getattr(self.entity, self.primary_key) == entity.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        locked = await db.session.scalar(statement)
        row = locked if locked is not None else entity
        return dict(getattr(row, "custom_data", None) or {})

    async def on_before_create(
        self, model: Any, background_tasks: Any = None
    ) -> dict[str, Any] | None:
        """BetterCRUD hook: validate and apply custom values before insert."""
        return await self.apply_custom_data(model, mode="create")

    async def on_before_update(
        self, entity: ModelType, model: Any, background_tasks: Any = None
    ) -> dict[str, Any] | None:
        """BetterCRUD hook: merge and validate custom values before update."""
        return await self.apply_custom_data(model, entity=entity, mode="update")

    async def _create_one_entity(
        self,
        request: Request,
        model: Any,
        db_session: Any,
        background_tasks: Any = None,
    ) -> ModelType:
        """BetterCRUD hook: apply the ownership stamp before inserting."""
        stamp = self._ownership_stamp(request)
        if stamp:
            request.state.auth_persist = {
                **(getattr(request.state, "auth_persist", None) or {}),
                **stamp,
            }
        return await super()._create_one_entity(
            request, model, db_session, background_tasks=background_tasks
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
        scope: bool = True,
    ) -> Select[Any]:
        """Build a select for the application helpers.

        Args:
            search: BetterCRUD search dictionary.
            include_deleted: Keep soft-deleted rows.
            soft_delete: Apply the soft delete filter.
            joins: Relationships to outer join.
            options: Loader options.
            sorts: Sort specification.
            criterions: Extra ``WHERE`` expressions.
            scope: Apply the caller's data scope. Internal callers that must
                see every row pass ``False`` explicitly.

        Returns:
            The statement, ordered and filtered.
        """
        conds = []
        if criterions:
            conds = conds + criterions
        if search:
            conds = conds + self.create_search_condition(search)
        if scope:
            condition = self.scope_condition()
            if condition is not None:
                conds.append(condition)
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

    def _query_denylist(self, owner: Any) -> set[str]:
        declared = getattr(owner, "__query_deny__", ()) or ()
        return {name.lower() for name in (*settings.QUERY_FIELD_DENYLIST, *declared)}

    def _assert_queryable_field(self, field: str, joins: Any) -> None:
        """Reject filter/sort fields that are neither columns nor relationships.

        BetterCRUD resolves field names with ``getattr``, so without this check
        any mapped attribute (``password`` included) can be compared against and
        becomes a value oracle.
        """
        if field.startswith("custom_data."):
            key = field.removeprefix("custom_data.")
            if (
                not key
                or "." in key
                or self._custom_definition(key) is None
                or key.lower() in self._query_denylist(self.entity)
            ):
                raise InvalidFieldException(field)
            return
        parts = field.split(".")
        relationships = self.entity.__mapper__.relationships
        relation = None
        owner = self.entity
        for index, part in enumerate(parts):
            join_key = ".".join(parts[: index + 1])
            if joins and join_key in joins and joins[join_key].alias:
                relation = joins[join_key].alias
                owner = inspect(relation).mapper.class_
                continue
            if index < len(parts) - 1:
                if part not in relationships:
                    raise InvalidFieldException(field)
                owner = relationships[part].mapper.entity
                relation = owner
                relationships = owner.__mapper__.relationships
                continue
            target = relation if relation is not None else self.entity
            attribute = getattr(target, part, None)
            if not isinstance(attribute, InstrumentedAttribute):
                raise InvalidFieldException(field)
            if part.lower() in self._query_denylist(owner):
                raise InvalidFieldException(field)

    def get_model_field(self, field, joins=None):
        """Resolve a filter/sort field after checking it is queryable.

        The denylist applies to the entity owning the last path segment, so
        ``roles.password`` is rejected as well as a bare ``password``.
        """
        self._assert_queryable_field(field, joins)
        if field.startswith("custom_data."):
            # Search conditions resolve fields here; sorts go through
            # prepare_order(), which applies the sort-mode gate instead.
            return self._custom_ref(field, mode="filter")
        return super().get_model_field(field, joins)

    def prepare_order(self, query, sorts, joins=None):
        """Order by columns, with ``custom_data.<key>`` sorts nulls-last."""
        if not sorts or not any(
            str(item.get("field", "")).startswith("custom_data.") for item in sorts
        ):
            return super().prepare_order(query, sorts, joins)
        order_bys = []
        for item in sorts:
            field = item["field"]
            if field.startswith("custom_data."):
                ref = self._custom_ref(field, mode="sort")
                if ref.kind == "array":
                    raise InvalidFieldException(field)
                # A leading is-null key keeps NULLs last on every dialect,
                # for both directions.
                order_bys.append(ref.expr.is_(None))
                order_bys.append(
                    ref.expr.asc() if item["sort"] == "ASC" else ref.expr.desc()
                )
                continue
            column = super().get_model_field(field, joins)
            if item["sort"] == "ASC":
                order_bys.append(column.asc())
            elif item["sort"] == "DESC":
                order_bys.append(column.desc())
        return query.order_by(*order_bys)

    def build_query_expression(self, field, operator, value):
        """Coerce query-string values to the column type before comparing.

        Every value arrives as text. MySQL compares leniently; PostgreSQL
        rejects e.g. ``timestamp >= varchar``. ``$between`` and ``$in`` carry
        comma separated values, so they are built here rather than delegated.
        """
        if isinstance(field, CustomFieldRef):
            if self._cf_filter_keys is None or field.key not in self._cf_filter_keys:
                return false()
            return field.build(operator, value)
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

    async def crud_get_many(self, *args: Any, **kwargs: Any):
        """BetterCRUD list entry point: load custom-field access first."""
        await self.preload_custom_query_access()
        return await super().crud_get_many(*args, **kwargs)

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
        scope: bool = True,
    ) -> list[ModelType]:
        await self.preload_custom_query_access()
        query = self.build_query(
            search=search,
            include_deleted=include_deleted,
            soft_delete=True,
            joins=joins,
            options=options,
            sorts=sorts,
            criterions=criterions,
            scope=scope,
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
        scope: bool = True,
    ) -> Page[ModelType] | list[ModelType]:
        await self.preload_custom_query_access()
        query = self.build_query(
            search=search,
            include_deleted=True,
            soft_delete=True,
            joins=joins,
            options=options,
            sorts=sorts,
            criterions=criterions,
            scope=scope,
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
        scope: bool = True,
    ) -> ModelType:
        if not isinstance(criterions, list):
            criterions = [criterions]
        await self.preload_custom_query_access()
        query = self.build_query(
            include_deleted=include_deleted,
            soft_delete=True,
            options=options,
            sorts=sorts,
            criterions=criterions,
            scope=scope,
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
