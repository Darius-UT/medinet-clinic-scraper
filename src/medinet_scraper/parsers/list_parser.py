from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from bs4 import BeautifulSoup, Tag

from medinet_scraper.constants import LIST_TABLE_ID, PAGER_CONTAINER_CSS
from medinet_scraper.utils.text import clean_text, split_license_text, safe_int
from medinet_scraper.webforms import extract_postback, extract_postback_target


@dataclass(frozen=True)
class PagerLink:
    label: str
    event_target: str
    event_argument: str
    is_disabled: bool
    page_number: int | None


def _get_cell_text(cells: list[Tag], index: int) -> str:
    if index >= len(cells):
        return ""
    return clean_text(cells[index].get_text(" ", strip=True))


def _get_first_link(cell: Tag | None) -> Tag | None:
    if cell is None:
        return None
    link = cell.find("a")
    return link if isinstance(link, Tag) else None


def parse_list_records(
    html: str,
    *,
    source_page: int | None = None,
    table_id: str = LIST_TABLE_ID,
) -> list[dict[str, Any]]:
    """
    Parse the main license table.

    Expected table columns:
        0. STT
        1. Tên cơ sở
        2. Số giấy phép
        3. Địa chỉ
        4. Ngày cấp
        5. Tình trạng
        6. Mã cơ sở          hidden by CSS
        7. Số CCHN           hidden by CSS
    """
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table", id=table_id)

    if table is None:
        return []

    records: list[dict[str, Any]] = []

    rows = table.find_all("tr")
    for row in rows:
        if not isinstance(row, Tag):
            continue

        # Skip header row.
        if row.find("th"):
            continue

        cells = row.find_all("td")
        if len(cells) < 6:
            continue

        stt_raw = _get_cell_text(cells, 0)
        ten_co_so = _get_cell_text(cells, 1)
        so_giay_phep_raw = _get_cell_text(cells, 2)
        dia_chi = _get_cell_text(cells, 3)
        ngay_cap = _get_cell_text(cells, 4)
        tinh_trang = _get_cell_text(cells, 5)
        ma_co_so = _get_cell_text(cells, 6)
        so_cchn = _get_cell_text(cells, 7)

        so_giay_phep, ma_so_doanh_nghiep = split_license_text(so_giay_phep_raw)

        name_link = _get_first_link(cells[1] if len(cells) > 1 else None)
        license_link = _get_first_link(cells[2] if len(cells) > 2 else None)

        detail_event_target = ""
        license_event_target = ""

        if name_link is not None:
            detail_event_target = extract_postback_target(name_link.get("href"))

        if license_link is not None:
            license_event_target = extract_postback_target(license_link.get("href"))

        record = {
            "stt": safe_int(stt_raw) or stt_raw,
            "ten_co_so": ten_co_so,
            "so_giay_phep_raw": so_giay_phep_raw,
            "so_giay_phep": so_giay_phep,
            "ma_so_doanh_nghiep": ma_so_doanh_nghiep,
            "dia_chi": dia_chi,
            "ngay_cap": ngay_cap,
            "tinh_trang": tinh_trang,
            "ma_co_so": ma_co_so,
            "so_cchn": so_cchn,
            "detail_event_target": detail_event_target,
            "license_event_target": license_event_target,
            "source_page": source_page,
        }

        records.append(record)

    return records


def parse_pager_links(
    html: str,
    *,
    pager_css: str = PAGER_CONTAINER_CSS,
) -> list[PagerLink]:
    """
    Parse pagination links.

    Disabled numeric link usually represents the current page.
    Other links contain href="javascript:__doPostBack(...)".
    """
    soup = BeautifulSoup(html, "lxml")
    pager = soup.select_one(pager_css)

    if pager is None:
        return []

    links: list[PagerLink] = []

    for link in pager.find_all("a"):
        if not isinstance(link, Tag):
            continue

        label = clean_text(link.get_text(" ", strip=True))
        href = link.get("href")
        is_disabled = "aspNetDisabled" in (link.get("class") or [])

        event_target = ""
        event_argument = ""

        postback = extract_postback(href)
        if postback:
            event_target, event_argument = postback

        page_number = safe_int(label)

        links.append(
            PagerLink(
                label=label,
                event_target=event_target,
                event_argument=event_argument,
                is_disabled=is_disabled,
                page_number=page_number,
            )
        )

    return links


def parse_current_page(html: str) -> int | None:
    """
    Detect current page from disabled numeric pager link.
    """
    links = parse_pager_links(html)

    for link in links:
        if link.is_disabled and link.page_number is not None:
            return link.page_number

    return None


def parse_next_page_link(html: str) -> PagerLink | None:
    """
    Return the next numeric page link based on the current disabled page.
    """
    current_page = parse_current_page(html)
    if current_page is None:
        return None

    links = parse_pager_links(html)

    for link in links:
        if link.page_number == current_page + 1 and not link.is_disabled:
            return link

    return None


def parse_last_page_link(html: str) -> PagerLink | None:
    """
    Return the 'Trang cuối' link if present.
    """
    links = parse_pager_links(html)

    for link in links:
        if link.label.lower() == "trang cuối" and link.event_target:
            return link

    return None