"""Business description and operation type for operation logs.

``summary`` is the endpoint description (Swagger / frontend docs), while
``operation_desc`` is the business description shown in the log list. They are
stored separately so they do not pollute each other.
"""

from enum import IntEnum


class OperationType(IntEnum):
    """Operation type, rendered as the "operation type" column in the log list."""

    CREATE = 1  # create
    UPDATE = 2  # update
    DELETE = 3  # delete
    LOGIN = 4  # login
    LOGOUT = 5  # logout
    EXPORT = 6  # export
    OTHER = 99  # other
