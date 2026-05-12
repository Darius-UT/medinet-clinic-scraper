from __future__ import annotations

import logging
import time
from typing import Any

import requests
from requests.utils import requote_uri

from medinet_scraper.constants import DEFAULT_HEADERS, LICENSE_URL
from medinet_scraper.webforms import build_postback_payload


class MedinetClient:
    """
    HTTP client for the Medinet ASP.NET WebForms page.

    This client intentionally uses requests.Session instead of Playwright because
    the list data is already available in HTML responses and postbacks can be
    reproduced through POST payloads.
    """

    def __init__(
        self,
        settings: dict[str, Any],
        *,
        logger: logging.Logger | None = None,
    ) -> None:
        self.settings = settings
        self.logger = logger or logging.getLogger(__name__)

        site_settings = settings.get("site", {})
        request_settings = settings.get("request", {})

        self.license_url = site_settings.get("license_url", LICENSE_URL)

        # Important:
        # HTTP headers cannot safely contain raw Vietnamese characters.
        # Convert URL into percent-encoded ASCII form before using it in
        # request URL, Referer, or Origin-related logic.
        self.request_url = requote_uri(self.license_url)
        self.origin = self._origin_from_url(self.request_url)

        self.timeout_seconds = int(request_settings.get("timeout_seconds", 30))
        self.max_retries = int(request_settings.get("max_retries", 3))
        self.retry_backoff_seconds = float(
            request_settings.get("retry_backoff_seconds", 2)
        )
        self.delay_seconds = float(request_settings.get("delay_seconds", 0.5))

        configured_headers = request_settings.get("headers", {}) or {}
        headers = dict(DEFAULT_HEADERS)
        headers.update(configured_headers)

        self.session = requests.Session()
        self.session.headers.update(headers)

    def get_initial_page(self) -> str:
        """
        Load the first page.

        Usually this is a GET request. If the browser shows POST after reload,
        that is often because it reloads the latest submitted form state.
        """
        self.logger.info("Loading initial page: %s", self.license_url)

        response = self._request_with_retry(
            method="GET",
            url=self.request_url,
        )

        return self._response_text(response)

    def postback(
        self,
        current_html: str,
        event_target: str,
        event_argument: str = "",
        *,
        extra_fields: dict[str, Any] | None = None,
    ) -> str:
        """
        Submit an ASP.NET WebForms postback.

        current_html must be the latest HTML response because it contains the
        latest __VIEWSTATE and __EVENTVALIDATION.
        """
        payload = build_postback_payload(
            current_html,
            event_target=event_target,
            event_argument=event_argument,
            extra_fields=extra_fields,
        )

        self.logger.debug("POSTBACK event_target=%s", event_target)

        response = self._request_with_retry(
            method="POST",
            url=self.request_url,
            data=payload,
            headers={
                "Referer": self.request_url,
                "Origin": self.origin,
            },
        )

        return self._response_text(response)

    def close(self) -> None:
        self.session.close()

    def _request_with_retry(
        self,
        *,
        method: str,
        url: str,
        data: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            try:
                if self.delay_seconds > 0:
                    time.sleep(self.delay_seconds)

                response = self.session.request(
                    method=method,
                    url=url,
                    data=data,
                    headers=headers,
                    timeout=self.timeout_seconds,
                )

                response.raise_for_status()
                return response

            except requests.RequestException as exc:
                last_error = exc
                self.logger.warning(
                    "Request failed. method=%s url=%s attempt=%s/%s error=%s",
                    method,
                    url,
                    attempt,
                    self.max_retries,
                    exc,
                )

                if attempt < self.max_retries:
                    sleep_seconds = self.retry_backoff_seconds * attempt
                    time.sleep(sleep_seconds)

        raise RuntimeError(
            f"Request failed after {self.max_retries} attempts: {method} {url}"
        ) from last_error

    @staticmethod
    def _response_text(response: requests.Response) -> str:
        """
        Return response text with explicit encoding fallback.
        """
        if not response.encoding:
            response.encoding = "utf-8"

        return response.text

    @staticmethod
    def _origin_from_url(url: str) -> str:
        """
        Extract origin from a URL.

        Example:
            http://thongtin.medinet.org.vn/Gi%E1%BA%A5y...
            -> http://thongtin.medinet.org.vn
        """
        parts = url.split("/")
        if len(parts) >= 3:
            return f"{parts[0]}//{parts[2]}"
        return url