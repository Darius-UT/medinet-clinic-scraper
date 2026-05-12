from __future__ import annotations

import re
import unicodedata
from typing import Iterable


_WHITESPACE_RE = re.compile(r"\s+")
_BUSINESS_ID_RE = re.compile(
    r"Mã\s+số\s+DN.*?:\s*([A-Za-z0-9./\-]+)",
    flags=re.IGNORECASE | re.UNICODE,
)
_LICENSE_SPLIT_RE = re.compile(
    r"\s*-\s*Mã\s+số\s+DN.*?:",
    flags=re.IGNORECASE | re.UNICODE,
)


def normalize_unicode(value: str | None) -> str:
    """
    Normalize Vietnamese Unicode text into NFC form.
    """
    if value is None:
        return ""
    return unicodedata.normalize("NFC", str(value))


def normalize_spaces(value: str | None) -> str:
    """
    Collapse repeated spaces, tabs, newlines into a single space.
    """
    value = normalize_unicode(value)
    value = value.replace("\xa0", " ")
    value = _WHITESPACE_RE.sub(" ", value)
    return value.strip()


def clean_text(value: str | None) -> str:
    """
    General-purpose text cleaner for HTML-extracted text.
    """
    return normalize_spaces(value)


def clean_multiline_text(value: str | None) -> str:
    """
    Keep meaningful line breaks, but clean each line.
    """
    value = normalize_unicode(value)
    if not value:
        return ""

    lines = [normalize_spaces(line) for line in value.splitlines()]
    lines = [line for line in lines if line]
    return "\n".join(lines)


def first_non_empty(values: Iterable[str | None]) -> str:
    for value in values:
        cleaned = clean_text(value)
        if cleaned:
            return cleaned
    return ""


def extract_first_match(pattern: str, value: str | None, flags: int = 0) -> str:
    if not value:
        return ""

    match = re.search(pattern, value, flags)
    if not match:
        return ""

    if match.groups():
        return clean_text(match.group(1))

    return clean_text(match.group(0))


def split_license_text(raw_license_text: str | None) -> tuple[str, str]:
    """
    Split raw license cell text into:
        - license number
        - business registration number, if available

    Example raw text:
        00223/HCM-GPHĐ
        - Mã số DN/Đơn vị phụ thuộc của DN hoặc số GCN ĐKKD: 41C8004004

    Returns:
        ("00223/HCM-GPHĐ", "41C8004004")
    """
    raw = clean_multiline_text(raw_license_text)
    if not raw:
        return "", ""

    business_id_match = _BUSINESS_ID_RE.search(raw)
    business_id = business_id_match.group(1).strip() if business_id_match else ""

    # BeautifulSoup may collapse line breaks into spaces, so we cannot rely
    # only on the first line. Split before "- Mã số DN..." when available.
    license_part = _LICENSE_SPLIT_RE.split(raw, maxsplit=1)[0]

    if not license_part:
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        license_part = lines[0] if lines else raw

    return clean_text(license_part), clean_text(business_id)


def safe_int(value: str | None) -> int | None:
    cleaned = clean_text(value)
    if not cleaned:
        return None

    try:
        return int(cleaned)
    except ValueError:
        return None


def remove_prefix(value: str | None, prefix: str) -> str:
    cleaned = clean_text(value)
    if cleaned.lower().startswith(prefix.lower()):
        return clean_text(cleaned[len(prefix):])
    return cleaned