import asyncio
import csv
import hashlib
import json
import logging
import re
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
# The refresh route must finish inside the function's configured duration. Download,
# parsing, and the database write share this budget; see vercel.json's maxDuration.
REFRESH_BUDGET_SECONDS = 25.0
DOWNLOAD_TIMEOUT_SECONDS = 12.0
HTTP_TIMEOUT_SECONDS = 10.0
UPDATED_PATTERN = re.compile(r"^#+\s*Last updated:\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s*\(UTC\)")
EXPORT_URL = "https://urlhaus-api.abuse.ch/v2/files/exports"
DIGEST_BYTES = 16
logger = logging.getLogger(__name__)
# httpx logs the full request URL at INFO, and the Auth-Key is part of the export path.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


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
    retry_at: float = 0.0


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


class FeedError(ValueError):
    """An unusable provider response described without the request URL or Auth-Key."""


def load_urlhaus_feed_bytes(body: bytes) -> UrlhausFeed:
    if len(body) > MAX_FEED_BYTES:
        raise FeedError(f"URLhaus CSV is larger than 128 MiB ({len(body)} bytes)")
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise FeedError(f"URLhaus response is not UTF-8 ({_describe(body)})") from None
    try:
        return _read_feed(StringIO(text))
    except (ValueError, csv.Error) as exc:
        raise FeedError(f"{str(exc)[:120]} ({_describe(body)})") from None


def _describe(body: bytes) -> str:
    """Summarize a response's shape so refresh failures are diagnosable without logging feed rows."""
    head = body[:8]
    stripped = body.lstrip()
    if head.startswith(b"\x1f\x8b"):
        kind = "gzip"
    elif head.startswith(b"PK\x03\x04"):
        kind = "zip"
    elif not stripped:
        kind = "empty"
    elif stripped[:1] in (b"{", b"["):
        kind = "json"
    elif stripped[:1] == b"<":
        kind = "html"
    else:
        kind = "text"
    parts = [f"{len(body)} bytes", kind, f"head={head.hex()}"]
    if kind == "text":
        first = body.split(b"\n", 1)[0][:80]
        if first.startswith(b"#"):
            parts.append("first=" + first.decode("ascii", "replace"))
    return ", ".join(parts)


async def download_urlhaus_feed(auth_key: str, *, transport: httpx.AsyncBaseTransport | None = None) -> bytes:
    """Download the current snapshot. The key stays in the URL path, so never log the request URL."""
    url = f"{EXPORT_URL}/{quote(auth_key, safe='')}/recent.csv"
    async with asyncio.timeout(DOWNLOAD_TIMEOUT_SECONDS), httpx.AsyncClient(
        transport=transport, timeout=HTTP_TIMEOUT_SECONDS, trust_env=False,
    ) as client:
        async with client.stream("GET", url, headers={"Accept": "text/csv", "Accept-Encoding": "identity"}) as response:
            content_type = response.headers.get("content-type", "")
            body = bytearray()
            async for chunk in response.aiter_bytes(65536):
                body.extend(chunk)
                if len(body) > MAX_FEED_BYTES:
                    raise FeedError(f"URLhaus CSV exceeded 128 MiB ({len(body)} bytes read)")
    if response.status_code != 200:
        raise FeedError(f"URLhaus HTTP {response.status_code}: {_provider_message(bytes(body), auth_key)}")
    if not body:
        raise FeedError("URLhaus response is empty")
    start = bytes(body).lstrip()[:1]
    if start in (b"{", b"["):
        raise FeedError(f"URLhaus returned JSON: {_provider_message(bytes(body), auth_key)}")
    if start == b"<":
        raise FeedError(f"URLhaus returned HTML ({_describe(bytes(body))})")
    if content_type and "csv" not in content_type.lower() and "text" not in content_type.lower():
        raise FeedError(f"Unexpected URLhaus content type: {content_type[:80]} ({_describe(bytes(body))})")
    return bytes(body)


def _provider_message(body: bytes, auth_key: str) -> str:
    """Extract a short provider error without echoing the request URL or the Auth-Key."""
    try:
        payload = json.loads(body)
    except ValueError:
        return "unrecognized body"
    value = payload
    for _ in range(2):
        if isinstance(value, dict):
            value = next((value[key] for key in ("message", "error", "detail") if key in value), None)
        else:
            break
    if not isinstance(value, str):
        return "unrecognized body"
    return value.replace(auth_key, "[key]")[:120]


def _read_feed(source: TextIO) -> UrlhausFeed:
    updated_at = None
    for line in source:
        line = line.rstrip("\r\n")
        updated = UPDATED_PATTERN.match(line)
        if updated:
            updated_at = datetime.strptime(updated[1], "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)

        header = line.removeprefix("#").lstrip()
        if header.startswith(("id,", '"id",')):
            # Banner lines are padded with '#' to a fixed width, so drop the trailing fill.
            fields = next(csv.reader([header.rstrip("# ")], skipinitialspace=True, strict=True))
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
