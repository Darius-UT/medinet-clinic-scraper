from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from medinet_scraper.client import MedinetClient
from medinet_scraper.parsers.list_parser import (
    parse_current_page,
    parse_list_records,
    parse_next_page_link,
)
from medinet_scraper.storage.checkpoint import save_raw_html, save_records_csv


@dataclass
class ListCrawlResult:
    records: list[dict[str, Any]]
    page_html_by_page: dict[int, str]


class ListCrawler:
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

        self.max_pages = self.crawler_settings.get("max_pages")
        self.max_records = self.crawler_settings.get("max_records")
        self.save_raw_enabled = bool(self.crawler_settings.get("save_raw_html", True))

        self.raw_list_pages_dir = self.output_settings.get(
            "raw_list_pages_dir",
            "data/raw/list_pages",
        )
        self.list_records_path = self.output_settings.get(
            "list_records_path",
            "data/interim/list_records.csv",
        )
        self.encoding = self.output_settings.get("encoding", "utf-8-sig")

    def run(self) -> ListCrawlResult:
        self.logger.info("Start crawling list pages.")

        html = self.client.get_initial_page()

        all_records: list[dict[str, Any]] = []
        page_html_by_page: dict[int, str] = {}
        seen_keys: set[str] = set()

        page_counter = 0

        while True:
            page_counter += 1

            current_page = parse_current_page(html) or page_counter
            self.logger.info("Parsing list page %s.", current_page)

            page_html_by_page[current_page] = html

            raw_html_path = ""
            if self.save_raw_enabled:
                raw_html_path = save_raw_html(
                    html,
                    self.raw_list_pages_dir,
                    f"list_page_{current_page}",
                )

            page_records = parse_list_records(html, source_page=current_page)

            for record in page_records:
                record["list_raw_html_path"] = raw_html_path
                record["list_crawled_at"] = datetime.now().isoformat(timespec="seconds")

                dedup_key = self._dedup_key(record)
                if dedup_key in seen_keys:
                    continue

                seen_keys.add(dedup_key)
                all_records.append(record)

                if self.max_records and len(all_records) >= int(self.max_records):
                    self.logger.info(
                        "Reached max_records=%s. Stop list crawling.",
                        self.max_records,
                    )
                    self._save(all_records)
                    return ListCrawlResult(
                        records=all_records,
                        page_html_by_page=page_html_by_page,
                    )

            self.logger.info(
                "Parsed %s records from page %s. Total records=%s.",
                len(page_records),
                current_page,
                len(all_records),
            )

            self._save(all_records)

            if self.max_pages and page_counter >= int(self.max_pages):
                self.logger.info("Reached max_pages=%s. Stop list crawling.", self.max_pages)
                break

            next_link = parse_next_page_link(html)
            if next_link is None or not next_link.event_target:
                self.logger.info("No next page link found. Stop list crawling.")
                break

            self.logger.info(
                "Move from page %s to page %s.",
                current_page,
                next_link.page_number,
            )

            html = self.client.postback(
                current_html=html,
                event_target=next_link.event_target,
                event_argument=next_link.event_argument,
            )

        self._save(all_records)

        self.logger.info("Finished list crawling. Total records=%s.", len(all_records))

        return ListCrawlResult(
            records=all_records,
            page_html_by_page=page_html_by_page,
        )

    def _save(self, records: list[dict[str, Any]]) -> None:
        save_records_csv(records, self.list_records_path, encoding=self.encoding)

    @staticmethod
    def _dedup_key(record: dict[str, Any]) -> str:
        ma_co_so = str(record.get("ma_co_so", "")).strip()
        so_giay_phep = str(record.get("so_giay_phep", "")).strip()
        ten_co_so = str(record.get("ten_co_so", "")).strip()
        dia_chi = str(record.get("dia_chi", "")).strip()

        if ma_co_so:
            return f"ma_co_so::{ma_co_so}"

        if so_giay_phep:
            return f"so_giay_phep::{so_giay_phep}"

        return f"fallback::{ten_co_so}::{dia_chi}"