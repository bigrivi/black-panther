"""Column types and defaults whose MySQL spelling is part of the shipped schema.

Keeping them in one place means no module branches on the dialect and a single
DDL serves both MySQL/MariaDB and PostgreSQL.
"""

import sqlalchemy as sa
from sqlalchemy.dialects import mysql, postgresql
from sqlalchemy.ext.compiler import compiles

#: One-byte integer on MySQL (``TINYINT``), ``SMALLINT`` everywhere else.
TINY_INT = sa.SmallInteger().with_variant(mysql.TINYINT(), "mysql")

#: ``JSONB`` on PostgreSQL: plain ``json`` has no equality operator, so any
#: ``SELECT DISTINCT`` over a table carrying one fails there.
JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


class BoolDefault(sa.sql.expression.ClauseElement):
    """Boolean server default: ``1``/``0`` on MySQL, ``true``/``false`` elsewhere.

    MySQL accepts both, but databases created before PostgreSQL support already
    store the numeric form, so the DDL must keep printing it.
    """

    inherit_cache = True
    __visit_name__ = "bool_default"

    def __init__(self, value: bool) -> None:
        self.value = value


@compiles(BoolDefault)
def _compile_bool_default(element: BoolDefault, compiler, **kw) -> str:
    if compiler.dialect.name == "mysql":
        return "1" if element.value else "0"
    return "true" if element.value else "false"


class UpdatedAtDefault(sa.sql.expression.ClauseElement):
    """Server default for ``updated_at``: MySQL's ``ON UPDATE`` clause, else ``now()``."""

    inherit_cache = True
    __visit_name__ = "updated_at_default"


@compiles(UpdatedAtDefault)
def _compile_updated_at_default(element: UpdatedAtDefault, compiler, **kw) -> str:
    if compiler.dialect.name == "mysql":
        return "CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"
    return "now()"
