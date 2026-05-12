from __future__ import annotations

import re
import unicodedata
from typing import Any

from bs4 import BeautifulSoup, Tag

from medinet_scraper.utils.text import clean_multiline_text, clean_text


KNOWN_SECTION_LABELS = [
    "Tên cơ sở",
    "Số giấy phép",
    "Địa chỉ",
    "Ngày cấp",
    "Tình trạng",
    "Người phụ trách chuyên môn kỹ thuật",
    "Người chịu trách nhiệm chuyên môn kỹ thuật",
    "Người phụ trách chuyên môn",
    "Phạm vi hoạt động chuyên môn",
    "Phạm vi hoạt động",
    "Thời gian làm việc",
    "Lịch làm việc",
    "Danh sách nhân sự",
    "Danh sách người hành nghề",
    "Danh mục kỹ thuật",
]


def parse_detail_page(html: str) -> dict[str, Any]:
    """
    Parse detail HTML returned after clicking a facility row.

    The real detail layout may vary, so this parser combines:
        1. table key-value extraction
        2. line-based label extraction
        3. raw text preservation
    """
    soup = BeautifulSoup(html, "lxml")
    root = _find_detail_root(soup)

    raw_text = clean_multiline_text(root.get_text("\n", strip=True))
    key_value_map = _extract_key_value_map(root)

    nguoi_phu_trach = _first_from_map_or_text(
        key_value_map,
        raw_text,
        labels=[
            "Người phụ trách chuyên môn kỹ thuật",
            "Người chịu trách nhiệm chuyên môn kỹ thuật",
            "Người phụ trách chuyên môn",
            "Phụ trách chuyên môn kỹ thuật",
        ],
    )

    pham_vi = _first_from_map_or_text(
        key_value_map,
        raw_text,
        labels=[
            "Phạm vi hoạt động chuyên môn",
            "Phạm vi hoạt động",
            "Phạm vi chuyên môn",
        ],
    )

    lich_lam_viec = _first_from_map_or_text(
        key_value_map,
        raw_text,
        labels=[
            "Thời gian làm việc",
            "Lịch làm việc",
            "Thời gian hoạt động",
        ],
    )

    danh_sach_nhan_su = _extract_section(
        raw_text,
        labels=[
            "Danh sách nhân sự",
            "Danh sách người hành nghề",
            "Nhân sự",
        ],
    )

    danh_muc_ky_thuat = _extract_section(
        raw_text,
        labels=[
            "Danh mục kỹ thuật",
            "Danh sách danh mục kỹ thuật",
            "Kỹ thuật chuyên môn",
        ],
    )

    return {
        "nguoi_phu_trach_chuyen_mon_ky_thuat": nguoi_phu_trach,
        "pham_vi_hoat_dong": pham_vi,
        "lich_lam_viec": lich_lam_viec,
        "danh_sach_nhan_su_raw": danh_sach_nhan_su,
        "danh_muc_ky_thuat_raw": danh_muc_ky_thuat,
        "detail_raw_text": raw_text,
    }


def _find_detail_root(soup: BeautifulSoup) -> Tag:
    selectors = [
        "#myGPHDModal .modal-dialog",
        "#myGPHDModal",
        ".modal-dialog",
        ".modal-content",
        "#dnn_ctr422_ModuleContent",
        "body",
    ]

    for selector in selectors:
        element = soup.select_one(selector)
        if isinstance(element, Tag) and clean_text(element.get_text(" ", strip=True)):
            return element

    return soup


def _extract_key_value_map(root: Tag) -> dict[str, str]:
    result: dict[str, str] = {}

    for row in root.find_all("tr"):
        if not isinstance(row, Tag):
            continue

        cells = row.find_all(["td", "th"])
        if len(cells) < 2:
            continue

        key = clean_text(cells[0].get_text(" ", strip=True)).rstrip(":")
        value = clean_text(" | ".join(cell.get_text(" ", strip=True) for cell in cells[1:]))

        if key and value:
            result[_normalize_label(key)] = value

    for container in root.find_all(["div", "p", "li"]):
        if not isinstance(container, Tag):
            continue

        text = clean_text(container.get_text(" ", strip=True))
        if not text or ":" not in text:
            continue

        key, value = text.split(":", 1)
        key = clean_text(key).rstrip(":")
        value = clean_text(value)

        if key and value and len(key) <= 120:
            result.setdefault(_normalize_label(key), value)

    return result


def _first_from_map_or_text(
    key_value_map: dict[str, str],
    raw_text: str,
    *,
    labels: list[str],
) -> str:
    from_map = _find_value_in_map(key_value_map, labels)
    if from_map:
        return from_map

    return _extract_label_value_from_text(raw_text, labels)


def _find_value_in_map(key_value_map: dict[str, str], labels: list[str]) -> str:
    normalized_labels = [_normalize_label(label) for label in labels]

    for map_key, value in key_value_map.items():
        for label in normalized_labels:
            if label in map_key or map_key in label:
                return clean_text(value)

    return ""


def _extract_label_value_from_text(raw_text: str, labels: list[str]) -> str:
    lines = [clean_text(line) for line in raw_text.splitlines()]
    lines = [line for line in lines if line]

    normalized_labels = [_normalize_label(label) for label in labels]
    known_labels = [_normalize_label(label) for label in KNOWN_SECTION_LABELS]

    for index, line in enumerate(lines):
        normalized_line = _normalize_label(line)

        matched = any(label in normalized_line for label in normalized_labels)
        if not matched:
            continue

        # Case: "Label: value"
        if ":" in line:
            _, value = line.split(":", 1)
            value = clean_text(value)
            if value:
                return value

        # Case: label and value are placed in adjacent cells/lines.
        values: list[str] = []
        for next_line in lines[index + 1 :]:
            normalized_next = _normalize_label(next_line)

            if any(
                known_label in normalized_next
                for known_label in known_labels
                if known_label not in normalized_labels
            ):
                break

            if next_line:
                values.append(next_line)

            if len(values) >= 3:
                break

        return clean_text(" ".join(values))

    return ""


def _extract_section(raw_text: str, labels: list[str]) -> str:
    lines = [clean_text(line) for line in raw_text.splitlines()]
    lines = [line for line in lines if line]

    normalized_labels = [_normalize_label(label) for label in labels]
    known_labels = [_normalize_label(label) for label in KNOWN_SECTION_LABELS]

    start_index = None

    for index, line in enumerate(lines):
        normalized_line = _normalize_label(line)
        if any(label in normalized_line for label in normalized_labels):
            start_index = index
            break

    if start_index is None:
        return ""

    section_lines: list[str] = []

    for line in lines[start_index + 1 :]:
        normalized_line = _normalize_label(line)

        is_next_known_section = any(
            known_label in normalized_line
            for known_label in known_labels
            if known_label not in normalized_labels
        )

        if is_next_known_section and section_lines:
            break

        section_lines.append(line)

        if len(section_lines) >= 200:
            break

    return clean_multiline_text("\n".join(section_lines))


def _normalize_label(value: str) -> str:
    value = clean_text(value).lower()
    value = value.replace(":", "")

    decomposed = unicodedata.normalize("NFD", value)
    without_accents = "".join(
        char for char in decomposed if unicodedata.category(char) != "Mn"
    )

    without_accents = without_accents.replace("đ", "d")
    without_accents = re.sub(r"[^a-z0-9]+", " ", without_accents)
    without_accents = re.sub(r"\s+", " ", without_accents)

    return without_accents.strip()