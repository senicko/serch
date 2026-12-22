from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID


@dataclass(frozen=True)
class User:
    id: UUID
    email: str


@dataclass(frozen=True)
class LoginCode:
    """A stored login code."""

    email: str
    code_hash: bytes


@dataclass(frozen=True)
class NewSession:
    """A created session. `token` is not stored and cannot be retrieved again."""

    token: str = field(repr=False)
    user: User
    lifetime: timedelta
