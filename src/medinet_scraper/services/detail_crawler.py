from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from medinet_scraper.client import MedinetClient
from medinet_scraper.parsers.detail_parser import parse_detail_page
from medinet_scraper.storage.checkpoint import (
    load_records_csv,
    load_text_file,
    save_raw_html,
    save_records_csv,
)


class DetailCrawler:
    def __init__(
        self,
        client: MedinetClient,
        settings: dict[str, Any],
        *,
        logger: logging.Logger | None = None,
    ) -> None:
        self.client = client
        self.settings = settings
        self.logger = logger or logging.getLogger(__name__)

        self.crawler_settings = settings.get("crawler", {})
        self.output_settings = settings.get("output", {})

        self.max_records = self.crawler_settings.get("max_records")
        self.save_raw_enabled = bool(self.crawler_settings.get("save_raw_html", True))

        self.raw_detail_pages_dir = self.output_settings.get(
            "raw_detail_pages_dir",
            "data/raw/detail_pages",
        )
        self.list_records_path = self.output_settings.get(
            "list_records_path",
            "data/interim/list_records.csv",
        )
        self.detail_records_path = self.output_settings.get(
            "detail_records_path",
            "data/interim/detail_records.csv",
        )
        self.errors_path = self.output_settings.get(
            "errors_path",
            "data/interim/crawl_errors.csv",
        )
        self.encoding = self.output_settings.get("encoding", "utf-8-sig")

    def run(
        self,
        list_records: list[dict[str, Any]] | None = None,
        page_html_by_page: dict[int, str] | None = None,
    ) -> list[dict[str, Any]]:
        self.logger.info("Start crawling detail pages.")

        if list_records is None:
            list_records = load_records_csv(
                self.list_records_path,
                encoding=self.encoding,
            )

        page_html_by_page = page_html_by_page or {}

        detail_records: list[dict[str, Any]] = []
        error_records: list[dict[str, Any]] = []

        page_html_cache: dict[int, str] = dict(page_html_by_page)

        records_to_crawl = list_records
        if self.max_records:
            records_to_crawl = records_to_crawl[: int(self.max_records)]

        for index, record in enumerate(records_to_crawl, start=1):
            ma_co_so = str(record.get("ma_co_so", "")).strip()
            ten_co_so = str(record.get("ten_co_so", "")).strip()
            source_page = self._safe_int(record.get("source_page"))
            event_target = (
                str(record.get("detail_event_target", "")).strip()
                or str(record.get("license_event_target", "")).strip()
            )

            self.logger.info(
                "Crawling detail %s/%s. ma_co_so=%s ten_co_so=%s",
                index,
                len(records_to_crawl),
                ma_co_so,
                ten_co_so,
            )

            if not event_target:
                error_records.append(
                    self._build_error_record(
                        record,
                        error_type="MISSING_EVENT_TARGET",
                        error_message="Missing detail_event_target and license_event_target.",
                    )
                )
                continue

            try:
                base_html = self._get_base_page_html(
                    record=record,
                    source_page=source_page,
                    page_html_cache=page_html_cache,
                )

                detail_html = self.client.postback(
                    current_html=base_html,
                    event_target=event_target,
                    event_argument="",
                )

                raw_detail_path = ""
                if self.save_raw_enabled:
                    filename = f"detail_page_{source_page}_{ma_co_so or index}"
                    raw_detail_path = save_raw_html(
                        detail_html,
                        self.raw_detail_pages_dir,
                        filename,
                    )

                parsed_detail = parse_detail_page(detail_html)
                parsed_detail["detail_raw_html_path"] = raw_detail_path

                detail_record = {
                    "ma_co_so": ma_co_so,
                    "so_giay_phep": str(record.get("so_giay_phep", "")).strip(),
                    "ten_co_so": ten_co_so,
                    "source_page": source_page,
                    "detail_event_target": event_target,
                    **parsed_detail,
                    "crawl_status": "OK",
                    "crawl_error": "",
                    "detail_crawled_at": datetime.now().isoformat(timespec="seconds"),
                }

                detail_records.append(detail_record)

            except Exception as exc:
                self.logger.exception(
                    "Failed to crawl detail. ma_co_so=%s ten_co_so=%s",
                    ma_co_so,
                    ten_co_so,
                )

                error_records.append(
                    self._build_error_record(
                        record,
                        error_type=type(exc).__name__,
                        error_message=str(exc),
                    )
                )

            if index % 25 == 0:
                self._save(detail_records, error_records)

        self._save(detail_records, error_records)

        self.logger.info(
            "Finished detail crawling. success=%s errors=%s",
            len(detail_records),
            len(error_records),
        )

        return detail_records

    def _get_base_page_html(
        self,
        *,
        record: dict[str, Any],
        source_page: int | None,
        page_html_cache: dict[int, str],
    ) -> str:
        if source_page is not None and source_page in page_html_cache:
            return page_html_cache[source_page]

        raw_path = str(record.get("list_raw_html_path", "")).strip()
        if raw_path:
            html = load_text_file(raw_path)
            if source_page is not None:
                page_html_cache[source_page] = html
            return html

        raise ValueError(
            "Cannot find source list page HTML for detail postback. "
            f"source_page={source_page}, ma_co_so={record.get('ma_co_so')}"
        )

    def _save(
        self,
        detail_records: list[dict[str, Any]],
        error_records: list[dict[str, Any]],
    ) -> None:
        save_records_csv(
            detail_records,
            self.detail_records_path,
            encoding=self.encoding,
        )
        save_records_csv(
            error_records,
            self.errors_path,
            encoding=self.encoding,
        )

    @staticmethod
    def _safe_int(value: Any) -> int | None:
        try:
            if value is None or str(value).strip() == "":
                return None
            return int(float(str(value)))
        except ValueError:
            return None

    @staticmethod
    def _build_error_record(
        record: dict[str, Any],
        *,
        error_type: str,
        error_message: str,
    ) -> dict[str, Any]:
        return {
            "ma_co_so": str(record.get("ma_co_so", "")).strip(),
            "so_giay_phep": str(record.get("so_giay_phep", "")).strip(),
            "ten_co_so": str(record.get("ten_co_so", "")).strip(),
            "source_page": str(record.get("source_page", "")).strip(),
            "detail_event_target": str(record.get("detail_event_target", "")).strip(),
            "error_type": error_type,
            "error_message": error_message,
            "error_at": datetime.now().isoformat(timespec="seconds"),
        }