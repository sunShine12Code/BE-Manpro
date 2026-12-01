from datetime import date
import re
from typing import Optional

_ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def sanitize_text(
    value: Optional[str],
    *,
    field_name: str,
    allow_empty: bool = False,
) -> Optional[str]:
    """Strip whitespace and reject HTML/script angle brackets to prevent stored XSS."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string")

    cleaned = value.strip()
    if "<" in cleaned or ">" in cleaned:
        raise ValueError(f"{field_name} contains disallowed characters ('<' or '>')")
    if not allow_empty and not cleaned:
        raise ValueError(f"{field_name} cannot be empty")
    return cleaned if cleaned else None


def parse_strict_iso_date(value: object, *, field_name: str = "expiry_date") -> date:
    """Validate and parse strict YYYY-MM-DD ISO date strings or date objects."""
    if isinstance(value, date) and not hasattr(value, "hour"):
        return value
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a valid ISO date string (YYYY-MM-DD)")

    cleaned = value.strip()
    if not _ISO_DATE_PATTERN.match(cleaned):
        raise ValueError(f"{field_name} must strictly follow YYYY-MM-DD format")
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"{field_name} is not a valid calendar date") from exc
