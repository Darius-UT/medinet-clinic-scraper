from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def project_path(relative_path: str | Path) -> Path:
    """
    Convert a project-relative path into an absolute path.

    Example:
        project_path("data/output/medinet_clinics.xlsx")
    """
    return PROJECT_ROOT / Path(relative_path)


def _set_nested(settings: dict[str, Any], section: str, key: str, value: Any) -> None:
    settings.setdefault(section, {})[key] = value


def _parse_optional_int(value: str | None) -> int | None:
    if value is None or value.strip() == "":
        return None
    return int(value)


def _parse_optional_bool(value: str | None) -> bool | None:
    if value is None or value.strip() == "":
        return None
    return value.strip().lower() in {"true", "1", "yes", "y", "on"}


def load_settings() -> dict[str, Any]:
    """
    Load settings from YAML and apply environment variable overrides.

    Priority:
        1. config/settings.yaml
        2. .env / system environment overrides
    """
    load_dotenv()

    settings_path = os.getenv("MEDINET_SETTINGS_PATH", "config/settings.yaml")
    settings_file = project_path(settings_path)

    if not settings_file.exists():
        raise FileNotFoundError(f"Settings file not found: {settings_file}")

    with settings_file.open("r", encoding="utf-8") as file:
        settings = yaml.safe_load(file) or {}

    base_url = os.getenv("MEDINET_BASE_URL")
    license_path = os.getenv("MEDINET_LICENSE_PATH")
    save_raw_html = _parse_optional_bool(os.getenv("MEDINET_SAVE_RAW_HTML"))
    max_pages = _parse_optional_int(os.getenv("MEDINET_MAX_PAGES"))
    max_records = _parse_optional_int(os.getenv("MEDINET_MAX_RECORDS"))
    log_level = os.getenv("LOG_LEVEL")

    if base_url:
        _set_nested(settings, "site", "base_url", base_url)

    if license_path:
        _set_nested(settings, "site", "license_path", license_path)

    site = settings.setdefault("site", {})
    if "base_url" in site and "license_path" in site:
        site["license_url"] = f"{site['base_url']}{site['license_path']}"

    if save_raw_html is not None:
        _set_nested(settings, "crawler", "save_raw_html", save_raw_html)

    if max_pages is not None:
        _set_nested(settings, "crawler", "max_pages", max_pages)

    if max_records is not None:
        _set_nested(settings, "crawler", "max_records", max_records)

    if log_level:
        _set_nested(settings, "logging", "level", log_level)

    return settings


def ensure_runtime_directories(settings: dict[str, Any]) -> None:
    """
    Ensure runtime directories exist before writing logs, raw HTML, CSV, or Excel.
    """
    output = settings.get("output", {})
    logging_settings = settings.get("logging", {})

    directory_keys = [
        "raw_list_pages_dir",
        "raw_detail_pages_dir",
    ]

    for key in directory_keys:
        path = output.get(key)
        if path:
            project_path(path).mkdir(parents=True, exist_ok=True)

    file_path_keys = [
        "list_records_path",
        "detail_records_path",
        "errors_path",
        "excel_path",
    ]

    for key in file_path_keys:
        path = output.get(key)
        if path:
            project_path(path).parent.mkdir(parents=True, exist_ok=True)

    log_file = logging_settings.get("log_file")
    if log_file:
        project_path(log_file).parent.mkdir(parents=True, exist_ok=True)