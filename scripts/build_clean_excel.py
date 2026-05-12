from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

LIST_PATH = ROOT / "data/interim/list_records.csv"
DETAIL_PATH = ROOT / "data/interim/detail_records.csv"
ERRORS_PATH = ROOT / "data/interim/crawl_errors.csv"

OUTPUT_PATH = ROOT / "data/output/medinet_clinics_cleaned.xlsx"


def read_csv_safe(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()

    try:
        return pd.read_csv(path, encoding="utf-8-sig", dtype=str).fillna("")
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def clean_text(value: Any) -> str:
    if value is None:
        return ""

    text = str(value)
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_between(text: str, start_label: str, end_labels: list[str]) -> str:
    text = clean_text(text)
    if not text:
        return ""

    start_pattern = re.escape(start_label)
    end_pattern = "|".join(re.escape(label) for label in end_labels)

    pattern = rf"{start_pattern}\s*:?\s*(.*?)(?:{end_pattern}|$)"
    match = re.search(pattern, text, flags=re.IGNORECASE | re.UNICODE)

    if not match:
        return ""

    return clean_text(match.group(1))


def extract_from_raw_lines(raw_text: str, label: str) -> str:
    """
    Extract value from raw text where layout is usually:
        Label:
        Value
    """
    if not raw_text:
        return ""

    lines = [clean_text(line) for line in str(raw_text).splitlines()]
    lines = [line for line in lines if line]

    normalized_label = clean_text(label).lower().rstrip(":")

    for index, line in enumerate(lines):
        current = clean_text(line).lower().rstrip(":")

        if current == normalized_label:
            if index + 1 < len(lines):
                return clean_text(lines[index + 1])

        if current.startswith(normalized_label + ":"):
            return clean_text(line.split(":", 1)[1])

    return ""


def clean_person_name(value: Any, raw_text: str = "") -> str:
    """
    Convert:
        'Họ tên: Hoàng Trọng Tâm Ngày sinh:'
    into:
        'Hoàng Trọng Tâm'

    If the current value is bad, fallback to detail_raw_text.
    """
    text = clean_text(value)

    patterns = [
        r"Họ\s*tên\s*:\s*(.+?)(?:Ngày\s*sinh|Giới\s*tính|Quốc\s*tịch|Số\s*chứng\s*chỉ|Phạm\s*vi|$)",
        r"Họ\s*tên\s+(.+?)(?:Ngày\s*sinh|Giới\s*tính|Quốc\s*tịch|Số\s*chứng\s*chỉ|Phạm\s*vi|$)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE | re.UNICODE)
        if match:
            return clean_text(match.group(1))

    raw_name = extract_from_raw_lines(raw_text, "Họ tên")
    if raw_name:
        return raw_name

    text = re.sub(r"^Họ\s*tên\s*:?", "", text, flags=re.IGNORECASE | re.UNICODE)
    text = re.split(
        r"Ngày\s*sinh|Giới\s*tính|Quốc\s*tịch|Số\s*chứng\s*chỉ|Phạm\s*vi",
        text,
        maxsplit=1,
        flags=re.IGNORECASE | re.UNICODE,
    )[0]

    return clean_text(text)


def extract_person_detail(raw_text: str, label: str) -> str:
    return extract_from_raw_lines(raw_text, label)


def extract_organization_type(raw_text: str) -> str:
    return extract_from_raw_lines(raw_text, "Hình thức tổ chức")


def summarize_scope(raw_text: str, max_chars: int = 500) -> str:
    """
    Build a short readable scope summary from the huge detail raw text.
    """
    if not raw_text:
        return ""

    section = extract_section(
        raw_text,
        start="Danh sách phạm vi hoạt động đã đăng ký",
        ends=[
            "Hình thức tổ chức",
            "Người phụ trách chuyên môn kỹ thuật",
            "Lịch làm việc",
            "Danh mục kỹ thuật",
            "Danh sách nhân sự",
        ],
    )

    if not section:
        return ""

    lines = [clean_text(line) for line in section.splitlines()]
    lines = [line for line in lines if line]

    # Keep likely headings and short phrases; avoid overloading the clean sheet.
    selected: list[str] = []
    seen: set[str] = set()

    for line in lines:
        if line.lower() in {"skip navigation links.", "(click chọn để xem chi tiết)"}:
            continue

        # Prefer short specialty/group names.
        if len(line) <= 80:
            key = line.lower()
            if key not in seen:
                selected.append(line)
                seen.add(key)

        if len("; ".join(selected)) >= max_chars:
            break

    summary = "; ".join(selected)
    return summary[:max_chars].strip()


def extract_section(raw_text: str, start: str, ends: list[str]) -> str:
    if not raw_text:
        return ""

    lines = [clean_text(line) for line in str(raw_text).splitlines()]
    lines = [line for line in lines if line]

    start_index = None

    for index, line in enumerate(lines):
        if line.lower().rstrip(":") == start.lower().rstrip(":"):
            start_index = index + 1
            break

    if start_index is None:
        return ""

    end_labels = {label.lower().rstrip(":") for label in ends}
    result: list[str] = []

    for line in lines[start_index:]:
        if line.lower().rstrip(":") in end_labels:
            break
        result.append(line)

    return "\n".join(result).strip()


def summarize_schedule(raw_text: str) -> str:
    if not raw_text:
        return ""

    section = extract_section(
        raw_text,
        start="Lịch làm việc",
        ends=[
            "Danh mục kỹ thuật",
            "Danh sách nhân sự",
            "Danh sách file nhân sự",
            "Thông tin chi tiết chứng chỉ hành nghề Y",
        ],
    )

    if not section:
        return ""

    lines = [clean_text(line) for line in section.splitlines()]
    lines = [line for line in lines if line]
    joined = " | ".join(lines)

    # Keep it short for the clean sheet.
    joined = joined.replace("(click chọn để xem chi tiết)", "")
    joined = clean_text(joined)

    return joined[:300]


def yes_no(value: Any) -> str:
    return "Có" if clean_text(value) else "Không"


def truncate_excel_text(value: Any, max_len: int = 32000) -> str:
    text = str(value) if value is not None else ""
    if len(text) <= max_len:
        return text
    return text[:max_len] + "\n...[TRUNCATED]"


def build_all_records(list_df: pd.DataFrame, detail_df: pd.DataFrame) -> pd.DataFrame:
    if list_df.empty:
        return detail_df.copy()

    if detail_df.empty:
        return list_df.copy()

    merge_keys = choose_merge_keys(list_df, detail_df)

    if not merge_keys:
        merged = list_df.copy()
        merged["merge_note"] = "Không tìm thấy khóa merge phù hợp."
        return merged

    return list_df.merge(
        detail_df,
        on=merge_keys,
        how="left",
        suffixes=("", "_detail"),
    ).fillna("")


def choose_merge_keys(list_df: pd.DataFrame, detail_df: pd.DataFrame) -> list[str]:
    candidates = [
        ["ma_co_so"],
        ["so_giay_phep"],
        ["ten_co_so", "source_page"],
    ]

    for keys in candidates:
        if all(key in list_df.columns for key in keys) and all(
            key in detail_df.columns for key in keys
        ):
            return keys

    return []


def build_clean_sheet(all_df: pd.DataFrame) -> pd.DataFrame:
    df = all_df.copy()

    if "detail_raw_text" not in df.columns:
        df["detail_raw_text"] = ""

    if "nguoi_phu_trach_chuyen_mon_ky_thuat" not in df.columns:
        df["nguoi_phu_trach_chuyen_mon_ky_thuat"] = ""

    df["nguoi_phu_trach_sach"] = df.apply(
        lambda row: clean_person_name(
            row.get("nguoi_phu_trach_chuyen_mon_ky_thuat", ""),
            row.get("detail_raw_text", ""),
        ),
        axis=1,
    )

    df["ngay_sinh_nguoi_phu_trach"] = df["detail_raw_text"].apply(
        lambda text: extract_person_detail(text, "Ngày sinh")
    )
    df["gioi_tinh_nguoi_phu_trach"] = df["detail_raw_text"].apply(
        lambda text: extract_person_detail(text, "Giới tính")
    )
    df["quoc_tich_nguoi_phu_trach"] = df["detail_raw_text"].apply(
        lambda text: extract_person_detail(text, "Quốc tịch")
    )
    df["so_cchn_nguoi_phu_trach"] = df["detail_raw_text"].apply(
        lambda text: extract_person_detail(text, "Số chứng chỉ hành nghề")
    )
    df["pham_vi_nguoi_phu_trach"] = df["detail_raw_text"].apply(
        lambda text: extract_person_detail(text, "Phạm vi hoạt động")
    )
    df["hinh_thuc_to_chuc"] = df["detail_raw_text"].apply(extract_organization_type)
    df["pham_vi_hoat_dong_tom_tat"] = df["detail_raw_text"].apply(summarize_scope)
    df["lich_lam_viec_tom_tat"] = df["detail_raw_text"].apply(summarize_schedule)

    df["co_danh_sach_nhan_su"] = df.get("danh_sach_nhan_su_raw", "").apply(yes_no)
    df["co_danh_muc_ky_thuat"] = df.get("danh_muc_ky_thuat_raw", "").apply(yes_no)
    df["co_raw_detail"] = df.get("detail_raw_html_path", "").apply(yes_no)

    clean_columns = [
        ("stt", "STT"),
        ("ten_co_so", "Tên cơ sở"),
        ("so_giay_phep", "Số giấy phép"),
        ("ma_so_doanh_nghiep", "Mã số doanh nghiệp"),
        ("dia_chi", "Địa chỉ"),
        ("ngay_cap", "Ngày cấp"),
        ("tinh_trang", "Tình trạng"),
        ("ma_co_so", "Mã cơ sở"),
        ("so_cchn", "Số CCHN trên danh sách"),
        ("nguoi_phu_trach_sach", "Người phụ trách chuyên môn kỹ thuật"),
        ("ngay_sinh_nguoi_phu_trach", "Ngày sinh người phụ trách"),
        ("gioi_tinh_nguoi_phu_trach", "Giới tính"),
        ("quoc_tich_nguoi_phu_trach", "Quốc tịch"),
        ("so_cchn_nguoi_phu_trach", "Số CCHN người phụ trách"),
        ("pham_vi_nguoi_phu_trach", "Phạm vi hoạt động người phụ trách"),
        ("hinh_thuc_to_chuc", "Hình thức tổ chức"),
        ("pham_vi_hoat_dong_tom_tat", "Phạm vi hoạt động tóm tắt"),
        ("lich_lam_viec_tom_tat", "Lịch làm việc tóm tắt"),
        ("co_danh_sach_nhan_su", "Có danh sách nhân sự"),
        ("co_danh_muc_ky_thuat", "Có danh mục kỹ thuật"),
        ("source_page", "Trang nguồn"),
        ("detail_raw_html_path", "File HTML chi tiết"),
        ("crawl_status", "Trạng thái crawl"),
    ]

    output = pd.DataFrame()

    for source_col, display_col in clean_columns:
        if source_col in df.columns:
            output[display_col] = df[source_col]
        else:
            output[display_col] = ""

    return output.fillna("")


def build_raw_reference_sheet(all_df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "ma_co_so",
        "ten_co_so",
        "so_giay_phep",
        "detail_raw_html_path",
        "list_raw_html_path",
        "detail_raw_text",
    ]

    raw_df = pd.DataFrame()

    for col in columns:
        if col in all_df.columns:
            raw_df[col] = all_df[col]
        else:
            raw_df[col] = ""

    raw_df["detail_raw_text_preview"] = raw_df["detail_raw_text"].apply(
        lambda x: truncate_excel_text(x, 3000)
    )
    raw_df = raw_df.drop(columns=["detail_raw_text"])

    return raw_df.fillna("")


def build_summary_sheet(
    list_df: pd.DataFrame,
    detail_df: pd.DataFrame,
    errors_df: pd.DataFrame,
    clean_df: pd.DataFrame,
) -> pd.DataFrame:
    rows = [
        {
            "Chỉ số": "Thời điểm tạo file",
            "Giá trị": datetime.now().isoformat(timespec="seconds"),
        },
        {
            "Chỉ số": "Số dòng danh sách",
            "Giá trị": len(list_df),
        },
        {
            "Chỉ số": "Số dòng chi tiết",
            "Giá trị": len(detail_df),
        },
        {
            "Chỉ số": "Số dòng sheet sạch",
            "Giá trị": len(clean_df),
        },
        {
            "Chỉ số": "Số lỗi crawl",
            "Giá trị": len(errors_df),
        },
    ]

    if "Tình trạng" in clean_df.columns:
        for status, count in clean_df["Tình trạng"].value_counts().items():
            rows.append(
                {
                    "Chỉ số": f"Tình trạng: {status}",
                    "Giá trị": int(count),
                }
            )

    if "Người phụ trách chuyên môn kỹ thuật" in clean_df.columns:
        missing = (
            clean_df["Người phụ trách chuyên môn kỹ thuật"].astype(str).str.strip() == ""
        ).sum()
        rows.append(
            {
                "Chỉ số": "Thiếu người phụ trách chuyên môn kỹ thuật",
                "Giá trị": int(missing),
            }
        )

    return pd.DataFrame(rows)


def write_excel(
    clean_df: pd.DataFrame,
    raw_ref_df: pd.DataFrame,
    raw_all_df: pd.DataFrame,
    errors_df: pd.DataFrame,
    summary_df: pd.DataFrame,
) -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(OUTPUT_PATH, engine="openpyxl") as writer:
        clean_df.to_excel(writer, sheet_name="all_records_clean", index=False)
        summary_df.to_excel(writer, sheet_name="summary", index=False)
        errors_df.to_excel(writer, sheet_name="errors", index=False)
        raw_ref_df.to_excel(writer, sheet_name="raw_references", index=False)

        # Keep a raw-but-limited sheet. Full raw HTML remains in data/raw/detail_pages.
        raw_lite = raw_all_df.copy()
        if "detail_raw_text" in raw_lite.columns:
            raw_lite["detail_raw_text"] = raw_lite["detail_raw_text"].apply(
                lambda x: truncate_excel_text(x, 3000)
            )

        raw_lite.to_excel(writer, sheet_name="all_records_raw_lite", index=False)

        workbook = writer.book
        style_workbook(workbook)


def style_workbook(workbook) -> None:
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)

    for worksheet in workbook.worksheets:
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions

        for cell in worksheet[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for row in worksheet.iter_rows():
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)

        # Width presets for clean sheet.
        if worksheet.title == "all_records_clean":
            widths = {
                "A": 8,
                "B": 45,
                "C": 18,
                "D": 20,
                "E": 60,
                "F": 14,
                "G": 18,
                "H": 14,
                "I": 18,
                "J": 32,
                "K": 18,
                "L": 12,
                "M": 16,
                "N": 22,
                "O": 45,
                "P": 25,
                "Q": 55,
                "R": 45,
                "S": 18,
                "T": 18,
                "U": 14,
                "V": 45,
                "W": 16,
            }

            for col, width in widths.items():
                worksheet.column_dimensions[col].width = width

            for row_idx in range(2, worksheet.max_row + 1):
                worksheet.row_dimensions[row_idx].height = 45

        else:
            for column_cells in worksheet.columns:
                column_letter = get_column_letter(column_cells[0].column)
                max_len = 0

                for cell in column_cells:
                    value = "" if cell.value is None else str(cell.value)
                    max_len = max(max_len, min(len(value), 60))

                worksheet.column_dimensions[column_letter].width = max(12, min(max_len + 2, 40))

            for row_idx in range(2, min(worksheet.max_row + 1, 500)):
                worksheet.row_dimensions[row_idx].height = 35


def main() -> None:
    list_df = read_csv_safe(LIST_PATH)
    detail_df = read_csv_safe(DETAIL_PATH)
    errors_df = read_csv_safe(ERRORS_PATH)

    if list_df.empty:
        raise FileNotFoundError(f"Không tìm thấy hoặc rỗng: {LIST_PATH}")

    if detail_df.empty:
        print("Cảnh báo: detail_records.csv rỗng. File clean sẽ chỉ có dữ liệu danh sách.")

    all_df = build_all_records(list_df, detail_df)
    clean_df = build_clean_sheet(all_df)
    raw_ref_df = build_raw_reference_sheet(all_df)
    summary_df = build_summary_sheet(list_df, detail_df, errors_df, clean_df)

    write_excel(
        clean_df=clean_df,
        raw_ref_df=raw_ref_df,
        raw_all_df=all_df,
        errors_df=errors_df,
        summary_df=summary_df,
    )

    print(f"Created: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()