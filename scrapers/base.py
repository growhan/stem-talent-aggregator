"""
Base scraper: session management, rate limiting, retries.
All scrapers inherit from BaseScraper.
"""

import time
import logging
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

YEARS = list(range(2021, 2026))


def make_session(retries: int = 3, backoff: float = 1.0) -> requests.Session:
    session = requests.Session()
    session.headers.update(HEADERS)
    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


class BaseScraper:
    SOURCE = "base"
    DELAY = 1.5  # seconds between requests to same domain

    def __init__(self):
        self.session = make_session()
        self._last_request_time: float = 0.0

    def get(self, url: str, **kwargs) -> requests.Response:
        elapsed = time.time() - self._last_request_time
        if elapsed < self.DELAY:
            time.sleep(self.DELAY - elapsed)
        try:
            resp = self.session.get(url, timeout=20, **kwargs)
            resp.raise_for_status()
            self._last_request_time = time.time()
            return resp
        except requests.RequestException as e:
            logger.warning("GET %s failed: %s", url, e)
            raise

    def scrape(self) -> list[dict]:
        raise NotImplementedError
