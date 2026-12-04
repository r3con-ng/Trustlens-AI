import asyncio
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from secrets import token_hex

import pytest
from psycopg import AsyncConnection

from backend.app.engines.url_engine import analyze_url
from backend.app.history import MAX_REPORTS, owner_digest
from backend.app.main import app

pytestmark = pytest.mark.anyio
API = "/api/v1"
SCAN = f"{API}/analyze/url"
SCANS = f"{API}/scans"
EXAMPLE = "https://member:private-password@private-host.example/path?private-token=42"


def new_owner_headers():
    return {"Authorization": f"Bearer {token_hex(32)}"}


@pytest.fixture
def database(monkeypatch):
    app_dsn = os.getenv("TRUSTLENS_TEST_DATABASE_URL")
    admin_dsn = os.getenv("TRUSTLENS_TEST_DATABASE_ADMIN_URL")
    if not app_dsn or not admin_dsn:
        pytest.skip("Set both test DSNs for a disposable PostgreSQL database migrated to the current schema")
    monkeypatch.setenv("TRUSTLENS_DATABASE_URL", app_dsn)
    monkeypatch.setenv("VERCEL_ENV", "development")
    monkeypatch.setenv("CRON_SECRET", token_hex(32))
    return admin_dsn


async def test_private_routes_require_a_key_and_scanning_can_run_without_a_database(client):
    request = {"url": EXAMPLE, "save_report": True}
    assert (await client.get(SCANS)).status_code == 401
    assert (await client.post(SCAN, json=request)).status_code == 401
    headers = new_owner_headers()
    assert (await client.get(SCANS, headers=headers)).status_code == 503
    response = await client.post(SCAN, json=request, headers=headers)
    assert response.status_code == 200
    assert response.json()["history_status"] == "unavailable"


@pytest.mark.usefixtures("database")
async def test_configured_database_outage_does_not_interrupt_scans(running_client):
    session, state = running_client
    headers = new_owner_headers()
    assert (await session.get(SCANS, headers=headers)).json() == []
    await state["history"].pool.close()

    response = await session.post(SCAN, headers=headers, json={"url": EXAMPLE, "save_report": True})
    assert response.status_code == 200
    assert response.json()["assessment"] == "suspicious"
    assert response.json()["history_status"] == "unavailable"
    assert (await session.get(SCANS, headers=headers)).status_code == 503


@pytest.mark.usefixtures("database")
async def test_scan_marks_report_unavailable_when_capacity_evicts_it(running_client, monkeypatch):
    session, state = running_client

    async def evicted(_owner, _report):
        return False

    monkeypatch.setattr(state["history"], "save", evicted)
    response = await session.post(SCAN, headers=new_owner_headers(), json={"url": EXAMPLE, "save_report": True})
    assert response.status_code == 200
    assert response.json()["history_status"] == "unavailable"


async def test_hosted_history_requires_retention_configuration(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("TRUSTLENS_DATABASE_URL", "dbname=trustlens")
    monkeypatch.delenv("CRON_SECRET", raising=False)
    async with app.router.lifespan_context(app) as state:
        assert state["history"] is None


@pytest.mark.usefixtures("database")
async def test_opt_in_history_is_redacted_and_private_even_without_sql_owner_filters(running_client):
    session, state = running_client
    first, second = new_owner_headers(), new_owner_headers()
    first_owner = owner_digest(first["Authorization"])
    ordinary = await session.post(SCAN, json={"url": EXAMPLE}, headers=first)
    assert ordinary.json()["history_status"] is None
    assert (await session.get(SCANS, headers=first)).json() == []

    response = await session.post(f"{API}/analyze/message", json={
        "text": f"For reference: {EXAMPLE}", "save_report": True,
    }, headers=first)
    assert response.status_code == 200 and response.json()["history_status"] == "saved"
    report_id = response.json()["scan_id"]
    path = f"{SCANS}/{report_id}"
    feedback = {"scan_id": report_id, "verdict": "helpful"}
    try:
        assert (await session.get(SCANS, headers=second)).json() == []
        assert (await session.get(path, headers=second)).status_code == 404
        assert (await session.post(f"{API}/feedback", json=feedback, headers=second)).status_code == 404
        assert (await session.delete(path, headers=second)).status_code == 204
        reports = (await session.get(SCANS, headers=first)).json()
        assert [item["scan_id"] for item in reports] == [report_id]
        saved = await session.get(path, headers=first)
        assert saved.status_code == 200
        for private in ("private-password", "private-host", "private-token", "For reference:", "embedded_urls", "owner_digest"):
            assert private not in saved.text
        assert "embedded_userinfo" in {indicator["name"] for indicator in saved.json()["indicators"]}
        assert (await session.post(f"{API}/feedback", json=feedback, headers=first)).status_code == 204
        assert (await session.post(f"{API}/feedback", json=feedback | {"verdict": "too_strong"}, headers=first)).status_code == 204

        other_owner = owner_digest(second["Authorization"])
        async with state["history"].connection(first_owner) as connection:
            cursor = await connection.execute("SELECT verdict, review_status FROM public.trustlens_feedback")
            assert await cursor.fetchall() == [{"verdict": "too_strong", "review_status": "pending"}]
        for owner in (other_owner, None):
            async with state["history"].connection(owner) as connection:
                for table in ("trustlens_scan_reports", "trustlens_feedback"):
                    cursor = await connection.execute(f"SELECT scan_id FROM public.{table}")
                    assert await cursor.fetchall() == []
    finally:
        assert (await session.delete(SCANS, headers=first)).status_code == 204
    assert (await session.get(path, headers=first)).status_code == 404


async def test_history_caps_concurrent_saves_and_purge_removes_reports_and_feedback(database, running_client):
    session, state = running_client
    headers = new_owner_headers()
    owner = owner_digest(headers["Authorization"])
    history = state["history"]
    now = datetime.now(UTC)
    reports = [analyze_url("https://example.test").model_copy(update={"created_at": now + timedelta(milliseconds=index)})
               for index in range(MAX_REPORTS + 2)]
    try:
        for start in range(0, len(reports), 4):
            await asyncio.gather(*(history.save(owner, report) for report in reports[start:start + 4]))
        saved = await history.list(owner)
        assert [item.scan_id for item in saved] == [report.scan_id for report in reversed(reports[2:])]

        stale = analyze_url("https://example.test").model_copy(update={"created_at": now - timedelta(days=1)})
        assert await history.save(owner, stale) is False
        assert stale.scan_id not in {item.scan_id for item in await history.list(owner)}

        report_id = reports[-1].scan_id
        feedback = {"scan_id": report_id, "verdict": "helpful"}
        assert (await session.post(f"{API}/feedback", json=feedback, headers=headers)).status_code == 204
        async with await AsyncConnection.connect(database) as admin:
            await admin.execute("UPDATE public.trustlens_scan_reports SET expires_at = now() WHERE scan_id = %s", (report_id,))
        assert (await session.get(f"{SCANS}/{report_id}", headers=headers)).status_code == 404
        assert (await session.post(f"{API}/feedback", json=feedback, headers=headers)).status_code == 404
        purge = f"{API}/maintenance/purge"
        assert (await session.get(purge)).status_code == 404
        assert (await session.get(purge, headers={"Authorization": f"Bearer {os.environ['CRON_SECRET']}"})).status_code == 204
        async with await AsyncConnection.connect(database) as admin:
            for table in ("trustlens_scan_reports", "trustlens_feedback"):
                cursor = await admin.execute(f"SELECT scan_id FROM public.{table} WHERE scan_id = %s", (report_id,))
                assert await cursor.fetchone() is None
    finally:
        await history.delete(owner)


@pytest.mark.usefixtures("database")
async def test_purge_uses_extended_timeouts(running_client, monkeypatch):
    _, state = running_client
    history = state["history"]
    seen: dict[str, int] = {}
    original = history.connection

    @asynccontextmanager
    async def recording(owner=None, **kwargs):
        seen.update(kwargs)
        async with original(owner, **kwargs) as connection:
            yield connection

    monkeypatch.setattr(history, "connection", recording)
    await history.purge_expired()
    assert seen == {"statement_timeout": 15_000, "transaction_timeout": 20}


@pytest.mark.usefixtures("database")
async def test_urlhaus_snapshot_is_shared_through_the_database(database, running_client):
    _, state = running_client
    history = state["history"]
    updated_at = datetime.now(UTC).replace(microsecond=0)
    digests = bytes(range(32))
    try:
        await history.save_feed(updated_at, digests, 2)
        assert await history.load_feed() == (updated_at, digests, 2)
    finally:
        async with await AsyncConnection.connect(database) as admin:
            await admin.execute("DELETE FROM public.trustlens_feed_snapshots WHERE source = 'urlhaus'")
