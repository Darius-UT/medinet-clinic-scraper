from __future__ import annotations

import sys

from medinet_scraper.config import ensure_runtime_directories, load_settings
from medinet_scraper.services.pipeline import ScrapingPipeline
from medinet_scraper.utils.logger import setup_logger


def main() -> int:
    settings = load_settings()
    ensure_runtime_directories(settings)

    logger = setup_logger(settings)

    try:
        logger.info("Medinet scraper started.")

        pipeline = ScrapingPipeline(settings=settings, logger=logger)
        pipeline.run()

        logger.info("Medinet scraper finished successfully.")
        return 0

    except KeyboardInterrupt:
        logger.warning("Scraper interrupted by user.")
        return 130

    except Exception:
        logger.exception("Medinet scraper failed.")
        return 1


if __name__ == "__main__":
    sys.exit(main())