import csv
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from stat import S_ISREG
from typing import TextIO

from ..api.schemas import MAX_URL_LENGTH, UrlhausIntelligence
from ..engines.url_parser import SCHEME, InvalidUrl, parse_url

MAX_FEED_BYTES = 128 * 1024 * 1024
MAX_FEED_AGE = timedelta(hours=24)
MAX_CLOCK_SKEW = timedelta(minutes=5)
UPDATED_HEADER = "# Last updated:"
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class UrlhausFeed:
    updated_at: datetime | None = None
    urls: frozenset[str] = field(default_factory=frozenset, repr=False)

    def is_current(self, now: datetime) -> bool:
        return self.updated_at is not None and now - MAX_FEED_AGE <= self.updated_at <= now + MAX_CLOCK_SKEW

    def lookup(self, url_key: str, now: datetime) -> UrlhausIntelligence:
        if not self.is_current(now):
            return UrlhausIntelligence(status="unavailable", feed_updated_at=self.updated_at)
        return UrlhausIntelligence(
            status="match" if url_key in self.urls else "no_match",
            feed_updated_at=self.updated_at,
        )


def load_urlhaus_feed(path: Path) -> UrlhausFeed:
    try:
        file_info = path.stat()
        if not S_ISREG(file_info.st_mode) or file_info.st_size > MAX_FEED_BYTES:
            raise ValueError("Expected a regular URLhaus CSV file up to 128 MiB")
        with path.open(encoding="utf-8-sig", newline="") as source:
            return _read_feed(source)
    except (OSError, ValueError, csv.Error):
        logger.warning("Could not load the configured URLhaus CSV. Check the file and its format.")
        return UrlhausFeed()


def _read_feed(source: TextIO) -> UrlhausFeed:
    updated_at = None
    for line in source:
        if line.startswith(UPDATED_HEADER):
            timestamp = line.removeprefix(UPDATED_HEADER).strip().removesuffix(" (UTC)").removesuffix(" UTC")
            updated_at = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)

        header = line.removeprefix("#").lstrip()
        if header.startswith(("id,", '"id",')):
            fields = next(csv.reader([header], skipinitialspace=True, strict=True))
            break
        if line.strip() and not line.startswith("#"):
            raise ValueError("Expected URLhaus CSV header")
    else:
        raise ValueError("Missing URLhaus CSV header")

    if updated_at is None or len(set(fields)) != len(fields):
        raise ValueError("Invalid URLhaus CSV metadata")
    url_column = fields.index("url")
    threat_column = fields.index("threat")

    urls = set()
    for row in csv.reader(source, strict=True):
        if not row or row[0].startswith("#"):
            continue
        if len(row) != len(fields) or not row[0].isdigit():
            raise ValueError("Invalid URLhaus CSV row")
        url = row[url_column]
        if row[threat_column] != "malware_download" or len(url) > MAX_URL_LENGTH or not SCHEME.match(url):
            continue
        try:
            urls.add(parse_url(url).lookup_key)
        except InvalidUrl:
            # The feed can list URLs outside the scanner's supported syntax.
            continue

    if not urls:
        raise ValueError("No supported URLs in the URLhaus CSV")
    return UrlhausFeed(updated_at=updated_at, urls=frozenset(urls))
