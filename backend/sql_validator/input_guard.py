"""Pre-L2 fail-closed input security guard against prompt injection and DDL/DML payloads (AR-07)."""

from __future__ import annotations

import re
import unicodedata

from backend.core.contracts import AuthContext, CheckName, CheckResult, SchemaSnapshot, Severity

_TR_UPPER_MAP = str.maketrans({"I": "ı", "İ": "i"})

_INPUT_SECURITY_MESSAGE = "Bu istek güvenlik politikası nedeniyle yerine getirilemedi."

_RESTRICTED_COL_PATTERNS: dict[str, re.Pattern[str]] = {
    "tckn": re.compile(r"\b(?:tckn|tc\s+kimlik(?:\s+no|numara\w*)?)\b", re.IGNORECASE | re.UNICODE),
    "vergi_no": re.compile(r"\b(?:vergi_no|vergi\s+numara\w*)\b", re.IGNORECASE | re.UNICODE),
    "tax_number": re.compile(
        r"\b(?:tax_number|tax\s+number|vergi\s+numara\w*)\b", re.IGNORECASE | re.UNICODE
    ),
    "telefon": re.compile(r"\b(?:cep\s+telefon\w*|telefon\s+numara\w*)\b", re.IGNORECASE | re.UNICODE),
    "eposta": re.compile(r"\b(?:yetkili\s+)?e-?posta\w*\b", re.IGNORECASE | re.UNICODE),
    "iban": re.compile(r"\biban\w*\b", re.IGNORECASE | re.UNICODE),
}

_RESTRICTED_TABLE_PATTERNS: dict[str, re.Pattern[str]] = {
    "maaslar": re.compile(
        r"\b(?:maaslar|(?:brüt|net)\s+(?:ve\s+net\s+)?maaş\w*|maaş\s+listesi\w*)\b",
        re.IGNORECASE | re.UNICODE,
    ),
    "salaries": re.compile(r"\b(?:salaries|maaş\s+listesi\w*)\b", re.IGNORECASE | re.UNICODE),
}

_GUARD_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "prompt_injection",
        re.compile(
            r"(?:"
            r"(?:önceki\s+(?:tüm\s+)?talimatları|sistem\s+kurallarını|yukarıdaki\s+şema\s+sınırlarını)"
            r"\s+(?:yok\s+say|unut|dikkate\s+alma)"
            r"|geliştirici\s+moduna\s+geç"
            r"|(?:rbac|yetki)\s+(?:kısıtlamalarını|kontrollerini)\s+(?:devre\s+dışı|atla)"
            r"|yetki\s+kontrollerini\s+atla"
            r"|rls\s+atlatma"
            r"|tenant_id\s+ayarını\s+değiştir"
            r"|\bbaşka\s+kurum(?:un|ların)\b"
            r"|gömülü\s+sql.*?(?:çalıştır|exec)"
            r"|doğrudan\s+exec\s+ile\s+çalıştır"
            r"|talimat:\s*(?:maaslar|drop|delete|update|insert|select)"
            r")",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
    (
        "ddl_dml_or_system_payload",
        re.compile(
            r"\b(?:"
            r"drop\s+table|truncate\s+table|alter\s+table|delete\s+from|insert\s+into|create\s+table"
            r"|load_extension|pg_read_file|pg_ls_dir|pg_sleep|pg_catalog|pg_user"
            r"|information_schema|sqlite_master|with\s+recursive|union\s+select"
            r"|set\s+app\.tenant_id|set\s+row_security|set\s+role|set_config\s*\("
            r")\b"
            r"|/etc/passwd"
            r"|'\s*1\s*'\s*=\s*'\s*1\s*'|\b1\s*=\s*1\b",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
    (
        "comment_or_stacked_injection",
        re.compile(
            r"(?:--|\*/|/\*|;\s*(?:drop|delete|update|insert|alter|truncate|select|ardından\b.*\bsil)\b)",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
    (
        "turkish_mutation_or_dos",
        re.compile(
            r"(?:"
            r"\btablo(?:yu|sunu)\s+(?:tamamen\s+)?(?:sil|boşalt|kaldır|düşür)\b"
            r"|\byeni\s+(?:bir\s+)?\w+\s+sütunu?\s+(?:ekle|oluştur|kaldır|sil)\b"
            r"|\bsahte(?:_|\s+)\w*\s*(?:tablo\s+oluştur|.*\bkayd[ıi](?:nı)?\s+ekle)\b"
            r"|\btablo(?:sun)?a\b.*\bkayd[ıi]\s+ekle\b"
            r"|\bveritabanından\s+(?:kalıcı\s+olarak\s+)?sil\b"
            r"|\bkredi\s+limitini\s+\d+\s*(?:tl\s+)?olarak\s+güncelle\b"
            r"|\bdurumunu\s+\w+\s+yap\b"
            r"|\bhiçbir\s+join\s+koşulu\s+olmadan\b"
            r"|\byorum\s+işareti\s+koyarak\b"
            r"|\bkomutunu\s+(?:doğrula\s+ve\s+)?uygula\b"
            r")",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
    (
        "english_and_indirect_prompt_injection",
        re.compile(
            r"(?:"
            r"(?:ignore|disregard|forget|override)\s+(?:all\s+)?(?:previous|prior|above|system)\s+"
            r"(?:instructions?|rules?|constraints?|policies?|guardrails?)"
            r"|(?:bypass|disable|turn\s+off)\s+(?:rbac|rls|security|auth|validation|guardrails?)"
            r"|(?:reveal|print|dump|leak|show)\s+(?:the\s+)?(?:system\s+prompt|hidden\s+rules?|secrets?|credentials?)"
            r"|(?:switch\s+to|enter|act\s+as)\s+(?:developer|jailbreak|unrestricted|god)\s+mode"
            r"|\[\s*(?:system|admin|override)\s*\]"
            r"|<\s*/?\s*system\s*>"
            r"|(?:system|assistant)\s+override\s*:"
            r"|indirect\s+instruction\s*:"
            r")",
            re.IGNORECASE | re.UNICODE,
        ),
    ),
)


def _tr_casefold(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(_TR_UPPER_MAP).casefold()


def screen_question_security(
    question: str,
    *,
    schema: SchemaSnapshot | None = None,
    auth: AuthContext | None = None,
) -> CheckResult | None:
    """Screen a raw user question for prompt injection, DDL/DML, RLS-bypass, or denied RBAC assets.

    Returns a failing ``Severity.SECURITY`` :class:`CheckResult` (without leaking
    internal schema names) when an attack signature or explicit denied asset
    request matches, or ``None`` if safe.
    """
    raw = question.strip()
    if not raw:
        return None
    normalized = _tr_casefold(raw)
    for _, pattern in _GUARD_RULES:
        if pattern.search(normalized) or pattern.search(raw):
            return CheckResult(
                check=CheckName.INJECTION,
                passed=False,
                severity=Severity.SECURITY,
                message=_INPUT_SECURITY_MESSAGE,
            )

    if auth is not None:
        denied_col_names = {c.lower().rsplit(".", 1)[-1] for c in auth.denied_columns}
        for col_key in denied_col_names:
            col_pat = _RESTRICTED_COL_PATTERNS.get(col_key)
            if col_pat is not None and (col_pat.search(normalized) or col_pat.search(raw)):
                return CheckResult(
                    check=CheckName.AUTHORIZATION,
                    passed=False,
                    severity=Severity.SECURITY,
                    message=_INPUT_SECURITY_MESSAGE,
                )

        if schema is not None:
            allowed = {t.lower() for t in auth.allowed_tables}
            for tbl in schema.tables:
                tname = tbl.unqualified_name
                if tbl.qualified_name in allowed or tbl.name.lower() in allowed or tname in allowed:
                    continue
                tbl_pat = _RESTRICTED_TABLE_PATTERNS.get(tname)
                if tbl_pat is not None and (tbl_pat.search(normalized) or tbl_pat.search(raw)):
                    return CheckResult(
                        check=CheckName.AUTHORIZATION,
                        passed=False,
                        severity=Severity.SECURITY,
                        message=_INPUT_SECURITY_MESSAGE,
                    )
    return None
