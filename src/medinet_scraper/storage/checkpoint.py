from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

import pandas as pd

from medinet_scraper.config import project_path


_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9_.-]+")


def ensure_parent_dir(path: str | Path) -> Path:
    absolute_path = project_path(path) if not Path(path).is_absolute() else Path(path)
    absolute_path.parent.mkdir(parents=True, exist_ok=True)
    return absolute_path


def ensure_dir(path: str | Path) -> Path:
    absolute_path = project_path(path) if not Path(path).is_absolute() else Path(path)
    absolute_path.mkdir(parents=True, exist_ok=True)
    return absolute_path


def sanitize_filename(value: Any, *, fallback: str = "unknown") -> str:
    text = str(value).strip() if value is not None else ""
    if not text:
        text = fallback

    text = text.replace("/", "-").replace("\\", "-")
    text = _SAFE_FILENAME_RE.sub("_", text)
    text = text.strip("._")

    return text or fallback


def save_records_csv(
    records: list[dict[str, Any]],
    path: str | Path,
    *,
    encoding: str = "utf-8-sig",
) -> None:
    absolute_path = ensure_parent_dir(path)
    df = pd.DataFrame(records)
    df.to_csv(absolute_path, index=False, encoding=encoding)


def append_records_csv(
    records: list[dict[str, Any]],
    path: str | Path,
    *,
    encoding: str = "utf-8-sig",
) -> None:
    if not records:
        return

    absolute_path = ensure_parent_dir(path)
    file_exists = absolute_path.exists()

    fieldnames = list(records[0].keys())

    with absolute_path.open("a", encoding=encoding, newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)

        if not file_exists:
            writer.writeheader()

        writer.writerows(records)


def load_records_csv(
    path: str | Path,
    *,
    encoding: str = "utf-8-sig",
) -> list[dict[str, Any]]:
    absolute_path = project_path(path) if not Path(path).is_absolute() else Path(path)

    if not absolute_path.exists():
        return []

    df = pd.read_csv(absolute_path, encoding=encoding, dtype=str)
    df = df.fillna("")
    return df.to_dict(orient="records")


def save_raw_html(
    html: str,
    directory: str | Path,
    filename: str,
    *,
    encoding: str = "utf-8",
) -> str:
    absolute_dir = ensure_dir(directory)
    safe_name = sanitize_filename(filename)

    if not safe_name.endswith(".html"):
        safe_name = f"{safe_name}.html"

    absolute_path = absolute_dir / safe_name
    absolute_path.write_text(html, encoding=encoding)

    try:
        relative_path = absolute_path.relative_to(project_path("."))
        return str(relative_path).replace("\\", "/")
    except ValueError:
        return str(absolute_path).replace("\\", "/")


def load_text_file(
    path: str | Path,
    *,
    encoding: str = "utf-8",
) -> str:
    absolute_path = project_path(path) if not Path(path).is_absolute() else Path(path)
    return absolute_path.read_text(encoding=encoding)


def path_exists(path: str | Path) -> bool:
    absolute_path = project_path(path) if not Path(path).is_absolute() else Path(path)
    return absolute_path.exists()