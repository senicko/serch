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
    """A session that was just created, with the token that grants access to it."""

    token: str = field(repr=False)
    """The plain token. Only its hash is stored, so it cannot be retrieved again."""

    user: User
    lifetime: timedelta
