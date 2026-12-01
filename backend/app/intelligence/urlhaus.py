import asyncio
import csv
import hashlib
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from stat import S_ISREG
from typing import TextIO
from urllib.parse import quote

import httpx

from ..api.schemas import MAX_URL_LENGTH, UrlhausIntelligence
from ..engines.url_parser import SCHEME, InvalidUrl, parse_url

MAX_FEED_BYTES = 128 * 1024 * 1024
MAX_FEED_AGE = timedelta(hours=24)
MAX_CLOCK_SKEW = timedelta(minutes=5)
UPDATED_HEADER = "# Last updated:"
EXPORT_URL = "https://urlhaus-api.abuse.ch/v2/files/exports"
DIGEST_BYTES = 16
logger = logging.getLogger(__name__)


def _digest(url_key: str) -> bytes:
    return hashlib.blake2b(url_key.encode(), digest_size=DIGEST_BYTES).digest()


def _contains(digests: bytes, wanted: bytes) -> bool:
    """Binary search over fixed-width, sorted digests without building a list."""
    low, high = 0, len(digests) // DIGEST_BYTES
    while low < high:
        middle = (low + high) // 2
        offset = middle * DIGEST_BYTES
        candidate = digests[offset:offset + DIGEST_BYTES]
        if candidate < wanted:
            low = middle + 1
        elif candidate > wanted:
            high = middle
        else:
            return True
    return False


@dataclass(frozen=True)
class UrlhausFeed:
    updated_at: datetime | None = None
    digests: bytes = field(default=b"", repr=False)
    count: int = 0

    def is_current(self, now: datetime) -> bool:
        return self.updated_at is not None and now - MAX_FEED_AGE <= self.updated_at <= now + MAX_CLOCK_SKEW

    def lookup(self, url_key: str, now: datetime) -> UrlhausIntelligence:
        if not self.is_current(now):
            return UrlhausIntelligence(status="unavailable", feed_updated_at=self.updated_at)
        return UrlhausIntelligence(
            status="match" if _contains(self.digests, _digest(url_key)) else "no_match",
            feed_updated_at=self.updated_at,
        )


@dataclass
class FeedState:
    """Mutable holder so a cron refresh can replace the feed for later requests."""

    feed: UrlhausFeed | None = None


def build_feed(updated_at: datetime, urls: set[str] | frozenset[str]) -> UrlhausFeed:
    unique = sorted({_digest(url) for url in urls})
    return UrlhausFeed(updated_at=updated_at, digests=b"".join(unique), count=len(unique))


def feed_from_snapshot(updated_at: datetime, digests: bytes, count: int) -> UrlhausFeed:
    if count <= 0 or len(digests) != count * DIGEST_BYTES:
        raise ValueError("Invalid URLhaus snapshot")
    return UrlhausFeed(updated_at=updated_at, digests=bytes(digests), count=count)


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


def load_urlhaus_feed_bytes(body: bytes) -> UrlhausFeed:
    if len(body) > MAX_FEED_BYTES:
        raise ValueError("URLhaus CSV is larger than 128 MiB")
    return _read_feed(StringIO(body.decode("utf-8-sig")))


async def download_urlhaus_feed(auth_key: str, *, transport: httpx.AsyncBaseTransport | None = None) -> bytes:
    """Download the current snapshot. The key stays in the URL path, so never log the request URL."""
    url = f"{EXPORT_URL}/{quote(auth_key, safe='')}/recent.csv"
    async with asyncio.timeout(13), httpx.AsyncClient(transport=transport, timeout=11, trust_env=False) as client:
        async with client.stream("GET", url, headers={"Accept": "text/csv", "Accept-Encoding": "identity"}) as response:
            response.raise_for_status()
            body = bytearray()
            async for chunk in response.aiter_bytes(65536):
                body.extend(chunk)
                if len(body) > MAX_FEED_BYTES:
                    raise ValueError("URLhaus CSV is larger than 128 MiB")
    if not body:
        raise ValueError("URLhaus CSV is empty")
    return bytes(body)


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
    return build_feed(updated_at, urls)
