from __future__ import annotations

import logging
from typing import Any

from medinet_scraper.client import MedinetClient
from medinet_scraper.exporters.excel_exporter import ExcelExporter
from medinet_scraper.services.detail_crawler import DetailCrawler
from medinet_scraper.services.list_crawler import ListCrawler


class ScrapingPipeline:
    def __init__(
        self,
        settings: dict[str, Any],
        *,
        logger: logging.Logger | None = None,
    ) -> None:
        self.settings = settings
        self.logger = logger or logging.getLogger(__name__)

    def run(self) -> None:
        crawler_settings = self.settings.get("crawler", {})

        crawl_list_pages = bool(crawler_settings.get("crawl_list_pages", True))
        crawl_detail_pages = bool(crawler_settings.get("crawl_detail_pages", True))

        client = MedinetClient(self.settings, logger=self.logger)

        try:
            list_result = None

            if crawl_list_pages:
                list_crawler = ListCrawler(
                    client=client,
                    settings=self.settings,
                    logger=self.logger,
                )
                list_result = list_crawler.run()

            if crawl_detail_pages:
                detail_crawler = DetailCrawler(
                    client=client,
                    settings=self.settings,
                    logger=self.logger,
                )

                if list_result is not None:
                    detail_crawler.run(
                        list_records=list_result.records,
                        page_html_by_page=list_result.page_html_by_page,
                    )
                else:
                    detail_crawler.run()

            exporter = ExcelExporter(
                settings=self.settings,
                logger=self.logger,
            )
            exporter.export()

        finally:
            client.close()