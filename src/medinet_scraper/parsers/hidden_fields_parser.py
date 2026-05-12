from __future__ import annotations

from bs4 import BeautifulSoup

from medinet_scraper.constants import (
    FORM_ID,
    HIDDEN_FIELD_NAMES,
    REQUIRED_WEBFORMS_FIELDS,
)


def parse_hidden_fields(
    html: str,
    *,
    form_id: str = FORM_ID,
    include_all_hidden_inputs: bool = True,
) -> dict[str, str]:
    """
    Parse ASP.NET WebForms hidden fields from the current HTML response.

    Important:
        In ASP.NET WebForms, hidden fields such as __VIEWSTATE and
        __EVENTVALIDATION must be taken from the latest response before making
        the next postback request.
    """
    soup = BeautifulSoup(html, "lxml")

    form = soup.find("form", id=form_id)
    search_scope = form if form else soup

    fields: dict[str, str] = {}

    if include_all_hidden_inputs:
        hidden_inputs = search_scope.find_all("input", attrs={"type": "hidden"})
        for input_tag in hidden_inputs:
            name = input_tag.get("name")
            if not name:
                continue
            fields[name] = input_tag.get("value", "")

    for field_name in HIDDEN_FIELD_NAMES:
        input_tag = search_scope.find("input", attrs={"name": field_name})
        if input_tag is not None:
            fields[field_name] = input_tag.get("value", "")

    return fields


def validate_required_hidden_fields(hidden_fields: dict[str, str]) -> None:
    """
    Raise ValueError if required WebForms fields are missing.

    We require __VIEWSTATE and __EVENTVALIDATION because most postbacks will
    fail without them.
    """
    missing = [
        field_name
        for field_name in REQUIRED_WEBFORMS_FIELDS
        if field_name not in hidden_fields
    ]

    if missing:
        raise ValueError(
            "Missing required ASP.NET hidden fields: " + ", ".join(missing)
        )


def has_required_hidden_fields(html: str) -> bool:
    try:
        fields = parse_hidden_fields(html)
        validate_required_hidden_fields(fields)
        return True
    except ValueError:
        return False