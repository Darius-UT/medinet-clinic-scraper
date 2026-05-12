from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup

from medinet_scraper.constants import FORM_ID
from medinet_scraper.parsers.hidden_fields_parser import (
    parse_hidden_fields,
    validate_required_hidden_fields,
)


_POSTBACK_RE = re.compile(
    r"__doPostBack\(\s*'([^']*)'\s*,\s*'([^']*)'\s*\)",
    flags=re.IGNORECASE,
)


def extract_postback(href: str | None) -> tuple[str, str] | None:
    """
    Extract event target and event argument from a javascript:__doPostBack(...) href.

    Example:
        javascript:__doPostBack('dnn$ctr422$TimKiemGPHD$rptPager$ctl03$lnkPage','')

    Returns:
        ("dnn$ctr422$TimKiemGPHD$rptPager$ctl03$lnkPage", "")
    """
    if not href:
        return None

    match = _POSTBACK_RE.search(href)
    if not match:
        return None

    return match.group(1), match.group(2)


def extract_postback_target(href: str | None) -> str:
    postback = extract_postback(href)
    if not postback:
        return ""
    return postback[0]


def extract_postback_argument(href: str | None) -> str:
    postback = extract_postback(href)
    if not postback:
        return ""
    return postback[1]


def parse_form_fields(html: str, *, form_id: str = FORM_ID) -> dict[str, str]:
    """
    Parse regular form fields from the page.

    This is safer than sending only hidden fields because ASP.NET WebForms pages
    may expect empty textboxes, selected dropdowns, checked inputs, etc.
    """
    soup = BeautifulSoup(html, "lxml")
    form = soup.find("form", id=form_id)
    search_scope = form if form else soup

    fields: dict[str, str] = {}

    # input fields
    for input_tag in search_scope.find_all("input"):
        name = input_tag.get("name")
        if not name:
            continue

        input_type = (input_tag.get("type") or "text").lower()

        if input_type in {"submit", "button", "image", "file"}:
            continue

        if input_type in {"checkbox", "radio"} and not input_tag.has_attr("checked"):
            continue

        fields[name] = input_tag.get("value", "")

    # select fields
    for select_tag in search_scope.find_all("select"):
        name = select_tag.get("name")
        if not name:
            continue

        selected_option = select_tag.find("option", selected=True)
        if selected_option is None:
            selected_option = select_tag.find("option")

        fields[name] = selected_option.get("value", "") if selected_option else ""

    # textarea fields
    for textarea_tag in search_scope.find_all("textarea"):
        name = textarea_tag.get("name")
        if not name:
            continue

        fields[name] = textarea_tag.get_text() or ""

    return fields


def build_postback_payload(
    html: str,
    event_target: str,
    event_argument: str = "",
    *,
    extra_fields: dict[str, Any] | None = None,
    form_id: str = FORM_ID,
) -> dict[str, str]:
    """
    Build POST payload for ASP.NET WebForms postback.

    The payload must use the latest __VIEWSTATE and __EVENTVALIDATION taken
    from the current response.
    """
    if not event_target:
        raise ValueError("event_target must not be empty.")

    form_fields = parse_form_fields(html, form_id=form_id)
    hidden_fields = parse_hidden_fields(html, form_id=form_id)

    validate_required_hidden_fields(hidden_fields)

    payload: dict[str, str] = {}

    payload.update(form_fields)
    payload.update(hidden_fields)

    payload["__EVENTTARGET"] = event_target
    payload["__EVENTARGUMENT"] = event_argument or ""

    if extra_fields:
        for key, value in extra_fields.items():
            payload[str(key)] = "" if value is None else str(value)

    return payload