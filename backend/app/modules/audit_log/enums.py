"""Vocabulary of the audit trail.

Both are stored as plain strings so the list endpoint can filter them with a
plain ``$eq`` on either database, and so P4-12 can name events
``<entity>.<action>`` without a lookup table.
"""

from enum import StrEnum


class AuditAction(StrEnum):
    """What happened to the record."""

    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"


class ActorType(StrEnum):
    """Who performed the write."""

    HUMAN = "human"
    AGENT = "agent"
    SYSTEM = "system"
