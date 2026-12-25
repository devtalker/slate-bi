"""Authentication and minimal Fail-Closed row-level authorization."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

RoleType = Literal["admin", "developer", "viewer"]
VisibilityType = Literal["owner", "authenticated", "allowlist"]


class AuthError(PermissionError):
    """Raised when identity or permission checks fail."""


@dataclass(frozen=True)
class RequestContext:
    """Immutable identity & row-permission context constructed server-side."""

    user_id: str
    role: RoleType
    # Mapping: subject_code -> { perm_field -> allowed_values }
    # Explicit ["*"] grants unrestricted access; missing or empty list denies (Fail-Closed).
    row_perms: dict[str, dict[str, list[str]]] = field(default_factory=dict)

    def allowed_values(self, subject_code: str, perm_field: str) -> list[str] | None:
        subject_map = self.row_perms.get(subject_code) or self.row_perms.get("*")
        if not subject_map:
            return None
        if perm_field in subject_map:
            return subject_map[perm_field]
        # Case-insensitive fallback for Oracle/DM8 uppercase column names
        target = perm_field.lower()
        for k, v in subject_map.items():
            if k.lower() == target:
                return v
        # Explicit wildcard field entry (e.g., admin `{"*": {"*": ["*"]}}`)
        if "*" in subject_map:
            return subject_map["*"]
        return None


class AuthProvider(Protocol):
    def authenticate_token(self, bearer_token: str | None) -> RequestContext: ...

    def can_access_board(
        self,
        ctx: RequestContext,
        visibility: VisibilityType,
        owner_id: str,
        allowlist: list[str],
    ) -> bool: ...


class LocalAuthProvider:
    """Minimal built-in AuthProvider for standalone/MVP deployments."""

    def __init__(
        self,
        tokens: dict[str, RequestContext] | None = None,
        default_dev_token: str = "slate_dev_token_change_me",
    ) -> None:
        self._tokens: dict[str, RequestContext] = dict(tokens or {})
        if default_dev_token and default_dev_token not in self._tokens:
            self._tokens[default_dev_token] = RequestContext(
                user_id="dev_admin",
                role="admin",
                row_perms={"*": {"*": ["*"]}},
            )

    def register_token(self, token: str, ctx: RequestContext) -> None:
        self._tokens[token] = ctx

    def revoke_token(self, token: str) -> bool:
        return self._tokens.pop(token, None) is not None

    def authenticate_token(self, bearer_token: str | None) -> RequestContext:
        if not bearer_token:
            raise AuthError("Missing bearer token")
        token = bearer_token.strip()
        if token.lower().startswith("bearer "):
            token = token[7:].strip()
        ctx = self._tokens.get(token)
        if ctx is None:
            raise AuthError("Invalid or revoked bearer token")
        return ctx

    def can_access_board(
        self,
        ctx: RequestContext,
        visibility: VisibilityType,
        owner_id: str,
        allowlist: list[str],
    ) -> bool:
        if ctx.role == "admin":
            return True
        if visibility == "authenticated":
            return True
        if visibility == "owner":
            return ctx.user_id == owner_id
        if visibility == "allowlist":
            return (
                ctx.user_id == owner_id
                or ctx.user_id in allowlist
                or f"role:{ctx.role}" in allowlist
            )
        return False
