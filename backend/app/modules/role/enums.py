"""Row level data scope carried by a role.

The scope is stored as an int (``IntNameEnum``) so the database column stays a
TINYINT and the DTO exposes the same small set of values the frontend offers.
"""

from app.enums import IntNameEnum


class DataScope(IntNameEnum):
    """How much of a resource a role may see and change."""

    ALL = 1, "all"
    DEPARTMENT_AND_BELOW = 2, "department_and_below"
    DEPARTMENT = 3, "department"
    SELF = 4, "self"
