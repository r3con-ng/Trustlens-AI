import asyncio
import csv
import json
import logging
import socket
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient, MockTransport, Response

from backend.app.api import routes as routes_module
from backend.app.engines.url_parser import parse_url
from backend.app.history import HistoryUnavailable
from backend.app.intelligence.urlhaus import (
    DOWNLOAD_TIMEOUT_SECONDS,
    REFRESH_BUDGET_SECONDS,
    FeedError,
    FeedState,
    build_feed,
    download_urlhaus_feed,
    feed_from_snapshot,
    load_urlhaus_feed_bytes,
)
from backend.app.main import app

pytestmark = pytest.mark.anyio
SCAN_PATH = "/api/v1/analyze/url"
LISTED_URL = "https://files.example/Release?ref=private%2Fref"


@asynccontextmanager
async def urlhaus_client():
    async with app.router.lifespan_context(app) as state:
        async def app_with_state(scope, receive, send):
            await app({**scope, "state": state.copy()}, receive, send)

        async with AsyncClient(transport=ASGITransport(app=app_with_state), base_url="http://testserver") as session:
            yield session


def write_feed(path: Path, updated_at: datetime) -> None:
    with path.open("w", encoding="utf-8", newline="") as feed:
        feed.write("# abuse.ch URLhaus Database Dump (CSV)\n")
        feed.write(f"# Last updated: {updated_at:%Y-%m-%d %H:%M:%S} (UTC)\n")
        feed.write("# id,dateadded,url,url_status,last_online,threat,tags,urlhaus_link,reporter\n")
        writer = csv.writer(feed, quoting=csv.QUOTE_ALL)
        for identifier, url in enumerate((LISTED_URL, "https://other.example/"), start=1):
            writer.writerow([
                identifier, f"{updated_at:%Y-%m-%d %H:%M:%S}", url, "offline", "",
                "malware_download", "example,test", "provider-reference", "fixture",
            ])


def write_provider_feed(path: Path, updated_at: datetime) -> None:
    """Mirror the provider's download exactly: '# fill' banners, quoted fields, and CRLF rows."""
    banner = "#" * 80
    rows = [["id", "dateadded", "url", "url_status", "last_online", "threat", "tags", "urlhaus_link", "reporter"]]
    for identifier, url in enumerate((LISTED_URL, "https://other.example/"), start=1):
        rows.append([
            identifier, f"{updated_at:%Y-%m-%d %H:%M:%S}", url, "offline", "",
            "malware_download", "example,test", "provider-reference", "fixture",
        ])
    lines = [
        f"# abuse.ch URLhaus Database Dump (CSV) {banner}"[:80],
        f"# Last updated: {updated_at:%Y-%m-%d %H:%M:%S} (UTC) {banner}"[:80],
        f"# {','.join(rows[0])} {banner}"[:80],
    ]
    for row in rows[1:]:
        buffer = StringIO()
        csv.writer(buffer, quoting=csv.QUOTE_ALL, lineterminator="\r\n").writerow(row)
        lines.append(buffer.getvalue().rstrip("\r\n"))
    path.write_bytes("\r\n".join(lines).encode() + b"\r\n")


@pytest.fixture
def fresh_feed(tmp_path, monkeypatch):
    updated_at = datetime.now(UTC).replace(microsecond=0)
    path = tmp_path / "recent.csv"
    write_feed(path, updated_at)
    monkeypatch.setenv("TRUSTLENS_URLHAUS_CSV", str(path))
    return updated_at


async def test_urlhaus_match_is_local_evidence_and_does_not_expose_url_details(fresh_feed, monkeypatch):
    def unexpected_network(*_args, **_kwargs):
        pytest.fail("URLhaus reputation must not resolve or connect to any host during a scan")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected_network)
    monkeypatch.setattr(socket, "create_connection", unexpected_network)
    async with urlhaus_client() as client:
        capabilities = await client.get("/api/v1/capabilities")
        assert capabilities.json()["providers"] == ["urlhaus"]
        response = await client.post(SCAN_PATH, json={
            "url": "  HTTPS://FILES.EXAMPLE:443/Release?ref=private%2Fref#private-fragment  ",
        })
        root_match = await client.post(SCAN_PATH, json={"url": "Other.Example"})

    assert response.status_code == 200
    report = response.json()
    assert report["target"] == {"hostname": "files.example", "port": 443}
    assert report["assessment"] == "suspicious"
    assert report["threat_categories"] == ["malware_distribution"]
    assert report["risk_score"] is report["confidence"] is None
    assert [(item["name"], item["source"]) for item in report["indicators"]] == [("urlhaus_match", "urlhaus")]
    assert report["intelligence"] == {
        "status": "match", "sources": ["urlhaus"], "feed_updated_at": fresh_feed.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    check = next(check for check in report["checks"] if check["name"] == "reputation")
    assert check["status"] == "completed"
    assert check["title"]["en"] == "URLhaus reputation"
    assert all(f"{fresh_feed:%Y-%m-%d %H:%M:%S UTC}" in detail for detail in check["detail"].values())
    assert all(value not in response.text for value in ("private%2Fref", "private-fragment", "/Release", "provider-reference"))
    assert root_match.json()["intelligence"]["status"] == "match"


async def test_urlhaus_no_match_does_not_cover_other_resources_on_same_host(fresh_feed):
    async with urlhaus_client() as client:
        for url in (
            LISTED_URL.replace("https://", "http://"),
            LISTED_URL.replace("/Release", "/release"),
            LISTED_URL.replace("%2F", "/"),
            "https://files.example/Release",
            "https://other.example/?",
        ):
            response = await client.post(SCAN_PATH, json={"url": url})
            assert response.status_code == 200
            report = response.json()
            assert report["intelligence"]["status"] == "no_match", url
            assert report["assessment"] == "inconclusive"
            assert "urlhaus_match" not in {item["name"] for item in report["indicators"]}

        # Credentials do not change the destination, so they must not hide a listing.
        with_credentials = await client.post(SCAN_PATH, json={
            "url": LISTED_URL.replace("files.example", "user:private-password@files.example"),
        })
        credentialed = with_credentials.json()
        assert credentialed["target"] == {"hostname": "files.example", "port": None}
        assert credentialed["intelligence"]["status"] == "match"
        assert credentialed["assessment"] == "suspicious"
        assert {item["name"] for item in credentialed["indicators"]} == {
            "embedded_userinfo", "urlhaus_match",
        }
        assert "private-password" not in with_credentials.text


async def test_trailing_dot_host_is_canonicalized_for_exact_urlhaus_matching(fresh_feed):
    async with urlhaus_client() as client:
        response = await client.post(SCAN_PATH, json={
            "url": LISTED_URL.replace(".example/", ".example./"),
        })

    assert response.status_code == 200
    report = response.json()
    assert report["target"] == {"hostname": "files.example", "port": None}
    assert report["intelligence"]["status"] == "match"
    assert report["assessment"] == "suspicious"
    assert "urlhaus_match" in {item["name"] for item in report["indicators"]}


def test_parser_canonicalizes_the_trailing_dot_in_the_lookup_key():
    assert (
        parse_url("https://files.example./Release?ref=private%2Fref").lookup_key
        == parse_url("https://files.example/Release?ref=private%2Fref").lookup_key
    )


def test_parser_omits_userinfo_from_the_lookup_key_without_exposing_it():
    credentialed = parse_url("https://user:private-password@files.example/Release?ref=private%2Fref")
    plain = parse_url("https://files.example/Release?ref=private%2Fref")

    assert credentialed.lookup_key == plain.lookup_key
    assert credentialed.has_userinfo is True
    assert plain.has_userinfo is False
    assert credentialed.hostname == "files.example"
    assert "private-password" not in credentialed.lookup_key


def test_parser_keeps_scheme_port_path_and_query_distinct_in_the_lookup_key():
    base = parse_url("https://files.example/Release?ref=one")
    assert base.lookup_key != parse_url("https://files.example/release?ref=one").lookup_key
    assert base.lookup_key != parse_url("https://files.example/Release?ref=two").lookup_key
    assert base.lookup_key != parse_url("https://files.example/Release").lookup_key
    assert base.lookup_key != parse_url("https://files.example/Release?").lookup_key
    assert base.lookup_key != parse_url("http://files.example/Release?ref=one").lookup_key
    assert base.lookup_key != parse_url("https://files.example:8443/Release?ref=one").lookup_key
    # A fragment does not identify a different resource, so it is not part of the key.
    assert base.lookup_key == parse_url("https://files.example/Release?ref=one#private-fragment").lookup_key


@pytest.mark.parametrize("feed_state", ["missing", "malformed", "stale", "future"])
async def test_unusable_urlhaus_snapshot_falls_back_to_address_rules(feed_state, tmp_path, monkeypatch):
    path = tmp_path / "recent.csv"
    monkeypatch.setenv("TRUSTLENS_URLHAUS_CSV", str(path))
    updated_at = datetime.now(UTC).replace(microsecond=0)
    expected_timestamp = None
    if feed_state == "malformed":
        write_feed(path, updated_at)
        with path.open("a", encoding="utf-8") as feed:
            feed.write('"3","incomplete row')
    elif feed_state in {"stale", "future"}:
        updated_at += timedelta(hours=-25 if feed_state == "stale" else 1)
        write_feed(path, updated_at)
        expected_timestamp = updated_at.strftime("%Y-%m-%dT%H:%M:%SZ")

    async with urlhaus_client() as client:
        response = await client.post(SCAN_PATH, json={"url": LISTED_URL})
        rule_result = await client.post(SCAN_PATH, json={"url": "http://192.0.2.10/payment"})

    assert response.status_code == 200
    report = response.json()
    assert report["assessment"] == "inconclusive"
    assert report["indicators"] == []
    assert report["intelligence"] == {
        "status": "unavailable", "sources": ["urlhaus"], "feed_updated_at": expected_timestamp,
    }
    assert next(check for check in report["checks"] if check["name"] == "reputation")["status"] == "not_available"
    assert rule_result.json()["assessment"] == "suspicious"


async def test_current_urlhaus_snapshot_contributes_embedded_link_evidence(fresh_feed):
    async with urlhaus_client() as client:
        for slug, field in (("message", "text"), ("call-transcript", "transcript"), ("email", "email")):
            response = await client.post(f"/api/v1/analyze/{slug}", json={field: f"Here is the link: {LISTED_URL}"})
            assert response.status_code == 200
            report = response.json()
            assert report["intelligence"]["status"] == "match"
            assert report["assessment"] == "suspicious"
            assert report["embedded_urls"][0]["indicators"][-1]["source"] == "urlhaus"
        summary = (await client.get("/api/v1/intel/summary")).json()
        assert summary["status"] == "current"
        assert summary["listed_urls"] > 0


def test_provider_padded_dump_is_parsed(tmp_path):
    updated_at = datetime.now(UTC).replace(microsecond=0)
    path = tmp_path / "recent.csv"
    write_provider_feed(path, updated_at)

    feed = load_urlhaus_feed_bytes(path.read_bytes())
    now = datetime.now(UTC)

    assert feed.updated_at == updated_at and feed.count == 2
    assert feed.lookup(parse_url(LISTED_URL).lookup_key, now).status == "match"
    assert feed.lookup(parse_url("https://other.example/").lookup_key, now).status == "match"
    assert feed.lookup(parse_url("https://files.example/other").lookup_key, now).status == "no_match"


def test_compact_snapshot_round_trip_keeps_exact_matches(tmp_path):
    updated_at = datetime.now(UTC).replace(microsecond=0)
    path = tmp_path / "recent.csv"
    write_feed(path, updated_at)
    feed = load_urlhaus_feed_bytes(path.read_bytes())
    restored = feed_from_snapshot(feed.updated_at, feed.digests, feed.count)
    now = datetime.now(UTC)

    assert restored.count == 2 and len(restored.digests) == 32
    assert restored.lookup(parse_url(LISTED_URL).lookup_key, now).status == "match"
    assert restored.lookup(parse_url("https://other.example/").lookup_key, now).status == "match"
    assert restored.lookup(parse_url("https://files.example/other").lookup_key, now).status == "no_match"
    with pytest.raises(ValueError):
        feed_from_snapshot(updated_at, b"short", 2)


class RecordingHistory:
    def __init__(self):
        self.saved = None

    async def save_feed(self, updated_at, digests, count):
        self.saved = (updated_at, digests, count)


async def test_refresh_diagnostics_describe_the_body_without_the_key():
    def unauthorized(request):
        assert request.url.path.endswith("/secret-key/recent.csv")
        return Response(401, json={"status": 401, "message": "Invalid auth token"})

    with pytest.raises(FeedError) as error:
        await download_urlhaus_feed("secret-key", transport=MockTransport(unauthorized))
    assert "HTTP 401: Invalid auth token" in str(error.value)
    assert "secret-key" not in str(error.value)

    def keyed_json(request):
        return Response(200, json={"status": 200, "url": "https://example/secret-key/recent.csv"})

    with pytest.raises(FeedError) as error:
        await download_urlhaus_feed("secret-key", transport=MockTransport(keyed_json))
    assert "returned JSON" in str(error.value)
    assert "secret-key" not in str(error.value)

    with pytest.raises(FeedError) as error:
        load_urlhaus_feed_bytes(b"PK\x03\x04binary")
    message = str(error.value)
    assert "zip" in message and "head=504b0304" in message


async def test_download_does_not_log_the_auth_key(caplog):
    def ok(request):
        assert request.url.path.endswith("/secret-key/recent.csv")
        return Response(200, text="# abuse.ch URLhaus Database Dump (CSV)\n")

    with caplog.at_level(logging.INFO):
        body = await download_urlhaus_feed("secret-key", transport=MockTransport(ok))

    assert body.startswith(b"# abuse.ch")
    assert "secret-key" not in caplog.text


def test_gzip_body_is_reported_as_gzip():
    with pytest.raises(FeedError) as error:
        load_urlhaus_feed_bytes(b"\x1f\x8b\x08\x00compressed")
    assert "gzip" in str(error.value) and "head=1f8b0800" in str(error.value)


@asynccontextmanager
async def state_client(state):
    async def app_with_state(scope, receive, send):
        await app({**scope, "state": state}, receive, send)

    async with AsyncClient(transport=ASGITransport(app=app_with_state), base_url="http://testserver") as session:
        yield session


async def test_refresh_endpoint_downloads_and_replaces_the_snapshot(tmp_path, monkeypatch):
    updated_at = datetime.now(UTC).replace(microsecond=0)
    path = tmp_path / "recent.csv"
    write_feed(path, updated_at)
    secret = "cron-test-secret"
    monkeypatch.setenv("CRON_SECRET", secret)
    monkeypatch.setenv("URLHAUS_AUTH_KEY", "test-auth-key")

    async def fake_download(key, *, transport=None):
        assert key == "test-auth-key"
        return path.read_bytes()

    monkeypatch.setattr(routes_module, "download_urlhaus_feed", fake_download)
    history = RecordingHistory()
    store = FeedState()
    state = {"urlhaus": store, "history": history}
    auth = {"Authorization": f"Bearer {secret}"}
    route = "/api/v1/maintenance/refresh-urlhaus"

    async with state_client(state) as client:
        assert (await client.get(route)).status_code == 404
        assert (await client.get(route, headers={"Authorization": "Bearer wrong"})).status_code == 404
        assert (await client.get(route, headers=auth)).status_code == 204
        assert history.saved is not None and store.feed is not None
        assert store.feed.updated_at == updated_at
        summary = (await client.get("/api/v1/intelligence/summary")).json()
        assert summary == {
            "source": "urlhaus", "status": "current",
            "feed_updated_at": updated_at.strftime("%Y-%m-%dT%H:%M:%SZ"), "listed_urls": 2,
        }


class SnapshotHistory:
    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.calls = 0

    async def load_feed(self):
        self.calls += 1
        if isinstance(self.snapshot, Exception):
            raise self.snapshot
        return self.snapshot


async def test_stale_in_memory_feed_reloads_from_the_database():
    now = datetime.now(UTC).replace(microsecond=0)
    listed = build_feed(now, {LISTED_URL})
    stale = build_feed(now - timedelta(hours=30), {LISTED_URL})
    store = FeedState(stale)
    history = SnapshotHistory((listed.updated_at, listed.digests, listed.count))

    async with state_client({"urlhaus": store, "history": history}) as client:
        summary = (await client.get("/api/v1/intelligence/summary")).json()
        report = (await client.post(SCAN_PATH, json={"url": LISTED_URL})).json()

    assert history.calls == 1
    assert summary["status"] == "current" and summary["listed_urls"] == 1
    assert report["intelligence"]["status"] == "match"
    assert store.retry_at == 0.0


async def test_failed_reload_backs_off_between_scans():
    stale = build_feed(datetime.now(UTC) - timedelta(hours=30), {LISTED_URL})
    store = FeedState(stale)
    history = SnapshotHistory(HistoryUnavailable())

    async with state_client({"urlhaus": store, "history": history}) as client:
        first = (await client.post(SCAN_PATH, json={"url": LISTED_URL})).json()
        second = (await client.post(SCAN_PATH, json={"url": LISTED_URL})).json()

    assert history.calls == 1
    assert store.retry_at > 0
    assert first["intelligence"]["status"] == "unavailable"
    assert second["intelligence"]["status"] == "unavailable"


async def test_refresh_failure_keeps_the_previous_snapshot(tmp_path, monkeypatch):
    updated_at = datetime.now(UTC).replace(microsecond=0)
    path = tmp_path / "recent.csv"
    write_feed(path, updated_at)
    existing = load_urlhaus_feed_bytes(path.read_bytes())
    secret = "cron-test-secret"
    monkeypatch.setenv("CRON_SECRET", secret)
    monkeypatch.setenv("URLHAUS_AUTH_KEY", "test-auth-key")

    async def failing_download(key, *, transport=None):
        raise ValueError("unusable feed")

    monkeypatch.setattr(routes_module, "download_urlhaus_feed", failing_download)
    history = RecordingHistory()
    store = FeedState(existing)
    state = {"urlhaus": store, "history": history}

    async with state_client(state) as client:
        response = await client.get(
            "/api/v1/maintenance/refresh-urlhaus", headers={"Authorization": f"Bearer {secret}"},
        )
    assert response.status_code == 503
    assert store.feed is existing and history.saved is None


def test_refresh_time_budget_fits_the_function_duration():
    root = Path(__file__).resolve().parents[2]
    config = json.loads((root / "vercel.json").read_text())
    max_duration = config["functions"]["app.py"]["maxDuration"]

    assert DOWNLOAD_TIMEOUT_SECONDS < REFRESH_BUDGET_SECONDS
    assert REFRESH_BUDGET_SECONDS + 5 <= max_duration


@pytest.mark.parametrize("slow_stage", ["download", "save"])
async def test_refresh_time_budget_covers_download_and_save(tmp_path, monkeypatch, slow_stage):
    updated_at = datetime.now(UTC).replace(microsecond=0)
    path = tmp_path / "recent.csv"
    write_feed(path, updated_at)
    existing = load_urlhaus_feed_bytes(path.read_bytes())
    secret = "cron-test-secret"
    monkeypatch.setenv("CRON_SECRET", secret)
    monkeypatch.setenv("URLHAUS_AUTH_KEY", "test-auth-key")
    monkeypatch.setattr(routes_module, "REFRESH_BUDGET_SECONDS", 0.05)

    async def slow_download(key, *, transport=None):
        await asyncio.sleep(0.2)
        return path.read_bytes()

    async def fast_download(key, *, transport=None):
        return path.read_bytes()

    class SlowHistory(RecordingHistory):
        async def save_feed(self, *args):
            await asyncio.sleep(0.2)

    if slow_stage == "download":
        monkeypatch.setattr(routes_module, "download_urlhaus_feed", slow_download)
        history = RecordingHistory()
    else:
        monkeypatch.setattr(routes_module, "download_urlhaus_feed", fast_download)
        history = SlowHistory()
    store = FeedState(existing)

    async with state_client({"urlhaus": store, "history": history}) as client:
        response = await client.get(
            "/api/v1/maintenance/refresh-urlhaus", headers={"Authorization": f"Bearer {secret}"},
        )

    assert response.status_code == 503
    assert store.feed is existing

