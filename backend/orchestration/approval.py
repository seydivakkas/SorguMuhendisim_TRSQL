"""Server-side cryptographically committed SQL execution approval store (V2/F8.10)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
from datetime import UTC, datetime, timedelta

from pydantic import Field

from backend.auth import compute_policy_hash
from backend.core import (
    AuthContext,
    AuthorizationError,
    Contract,
    Dialect,
    ExecutionResult,
    SchemaSnapshot,
    SecurityViolation,
    SQLCandidate,
    Verdict,
)
from backend.core.ports import PolicyEnforcer, QueryExecutor, SQLValidatorPort


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ApprovalToken(Contract):
    """Immutable server-committed SQL execution plan bound to tenant/user/connection/scope/policy."""

    token_id: str = Field(min_length=1)
    nonce: str = Field(min_length=1)
    signature: str = Field(pattern=r"^[0-9a-f]{64}$")
    sql: str = Field(min_length=1)
    sql_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    dialect: Dialect
    question: str = ""
    tenant_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    connection_id: str = Field(min_length=1)
    scope_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    issued_at: datetime
    expires_at: datetime
    consumed: bool = False


class ExecutionApprovalStore:
    """Thread-safe one-time approval store preventing SQL/connection/role tampering & replay."""

    def __init__(self, *, ttl_seconds: int = 300, signing_key: bytes | None = None) -> None:
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds pozitif olmalıdır.")
        self._ttl = timedelta(seconds=ttl_seconds)
        self._key = signing_key or secrets.token_bytes(32)
        self._lock = threading.Lock()
        self._tokens: dict[str, ApprovalToken] = {}

    def _sign(
        self,
        *,
        token_id: str,
        nonce: str,
        sql_sha256: str,
        dialect: Dialect,
        tenant_id: str,
        user_id: str,
        connection_id: str,
        scope_hash: str,
        policy_hash: str,
        question: str = "",
    ) -> str:
        payload = "|".join(
            (
                token_id,
                nonce,
                sql_sha256,
                _sha256_text(question),
                dialect.value,
                tenant_id,
                user_id,
                connection_id,
                scope_hash,
                policy_hash,
            )
        ).encode("utf-8")
        return hmac.new(self._key, payload, hashlib.sha256).hexdigest()

    def issue_approval(
        self,
        *,
        auth: AuthContext,
        connection_id: str,
        scope_hash: str,
        dialect: Dialect,
        sql: str,
        question: str = "",
        now: datetime | None = None,
    ) -> ApprovalToken:
        """Issue an immutable HMAC-signed, expiring single-use approval token.

        ``sql`` must be the server-validated, policy-final SQL; ``question`` is kept so the
        approved execution can rebuild the deterministic report without calling the model.
        """
        if not sql.strip():
            raise ValueError("Boş SQL için onay belirteci üretilemez.")
        ts = now or datetime.now(UTC)
        token_id = secrets.token_urlsafe(24)
        nonce = secrets.token_hex(16)
        sql_hash = _sha256_text(sql)
        policy_hash = compute_policy_hash(auth)
        signature = self._sign(
            token_id=token_id,
            nonce=nonce,
            sql_sha256=sql_hash,
            dialect=dialect,
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            connection_id=connection_id,
            scope_hash=scope_hash,
            policy_hash=policy_hash,
            question=question,
        )
        token = ApprovalToken(
            token_id=token_id,
            nonce=nonce,
            signature=signature,
            sql=sql,
            sql_sha256=sql_hash,
            dialect=dialect,
            question=question,
            tenant_id=auth.tenant_id,
            user_id=auth.user_id,
            connection_id=connection_id,
            scope_hash=scope_hash,
            policy_hash=policy_hash,
            issued_at=ts,
            expires_at=ts + self._ttl,
            consumed=False,
        )
        with self._lock:
            self._tokens[token_id] = token
        return token

    def verify_and_consume(
        self,
        *,
        token_id: str,
        auth: AuthContext,
        connection_id: str,
        scope_hash: str,
        expected_sql: str | None = None,
        expected_dialect: Dialect | None = None,
        expected_sql_sha256: str | None = None,
        now: datetime | None = None,
    ) -> ApprovalToken:
        """Verify binding, expiry, signature, and consume single-use nonce before execution."""
        ts = now or datetime.now(UTC)
        current_policy_hash = compute_policy_hash(auth)

        with self._lock:
            token = self._tokens.get(token_id)
            if token is None:
                raise AuthorizationError("Bilinmeyen veya geçersiz çalışma onayı belirteci.")
            if token.consumed:
                raise SecurityViolation("Onay belirteci tekrar kullanılamaz (replay reddedildi).")
            if ts >= token.expires_at:
                raise AuthorizationError("Onay belirtecinin süresi dolduğu için yürütme reddedildi.")
            if token.tenant_id != auth.tenant_id or token.user_id != auth.user_id:
                raise AuthorizationError("Onay belirteci başka bir kullanıcı veya kiracıya ait.")
            if token.connection_id != connection_id:
                raise SecurityViolation("Bağlantı kimliği onaylanan çalışma planıyla eşleşmiyor.")
            if token.policy_hash != current_policy_hash or token.scope_hash != scope_hash:
                raise AuthorizationError(
                    "Kullanıcı rolü, politika veya şema kapsamı değişti; plan yeniden onay gerektirir."
                )
            if expected_dialect is not None and token.dialect is not expected_dialect:
                raise SecurityViolation("SQL lehçesi onaylanan çalışma planıyla eşleşmiyor.")
            if expected_sql is not None and _sha256_text(expected_sql) != token.sql_sha256:
                raise SecurityViolation("Değiştirilmiş SQL onaylı plan taahhüdüyle eşleşmiyor.")
            if expected_sql_sha256 is not None and not hmac.compare_digest(
                expected_sql_sha256, token.sql_sha256
            ):
                raise SecurityViolation("Değiştirilmiş SQL onaylı plan taahhüdüyle eşleşmiyor.")

            expected_sig = self._sign(
                token_id=token.token_id,
                nonce=token.nonce,
                sql_sha256=token.sql_sha256,
                dialect=token.dialect,
                tenant_id=token.tenant_id,
                user_id=token.user_id,
                connection_id=token.connection_id,
                scope_hash=token.scope_hash,
                policy_hash=token.policy_hash,
                question=token.question,
            )
            if not hmac.compare_digest(expected_sig, token.signature):
                raise SecurityViolation("Onay belirteci kriptografik imzası doğrulanamadı.")

            consumed_token = token.model_copy(update={"consumed": True})
            self._tokens[token_id] = consumed_token
            return consumed_token


def execute_approved_plan(
    *,
    store: ExecutionApprovalStore,
    token_id: str,
    auth: AuthContext,
    connection_id: str,
    scope_hash: str,
    schema: SchemaSnapshot,
    validator: SQLValidatorPort,
    policy: PolicyEnforcer,
    executor: QueryExecutor,
    expected_sql: str | None = None,
    expected_dialect: Dialect | None = None,
    now: datetime | None = None,
) -> ExecutionResult:
    """Verify & consume the approval token, re-run L6 validation/policy, then execute on L7."""
    token = store.verify_and_consume(
        token_id=token_id,
        auth=auth,
        connection_id=connection_id,
        scope_hash=scope_hash,
        expected_sql=expected_sql,
        expected_dialect=expected_dialect,
        now=now,
    )
    candidate = SQLCandidate(
        sql=token.sql,
        dialect=token.dialect,
        model_id="approved_execution_plan",
        attempt=1,
    )
    report = validator.validate(candidate, schema, auth)
    if report.verdict is Verdict.REJECTED:
        raise SecurityViolation("Onaylı plan L6 güvenlik doğrulamasından geçemedi.")
    approved = policy.approve(report, auth)
    return executor.run(approved)


__all__ = [
    "ApprovalToken",
    "ExecutionApprovalStore",
    "execute_approved_plan",
]
