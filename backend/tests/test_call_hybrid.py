"""Call transcript orchestration contract; only synthetic data and mock transports."""
import json
import logging
import socket
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from backend.app.explanations import ENDPOINT, OpenRouter
from backend.app.intelligence.urlhaus import FeedState, build_feed
from backend.app.main import app

pytestmark = pytest.mark.anyio
PATH = "/api/v1/analyze/call-transcript"
MARKER = "synthetic-private-transcript-marker"
LISTED = "https://fixture.example/test?ref=synthetic-private-query"
TRANSCRIPTS = [
    ("Caller: You will be arrested unless you pay. Do not tell anyone about this call.", "en", "suspicious"),
    ("मैं पुलिस से बोल रहा हूँ। आपको गिरफ़्तार किया जाएगा। किसी को इस कॉल के बारे में मत बताइए।", "hi", "suspicious"),
    ("Bank se bol raha hoon. Abhi screen share karo.", "hinglish", "suspicious"),
    ("I'm from your bank. Never tell anyone about this OTP. Do not share your screen.", "en", "inconclusive"),
]


@pytest.fixture
async def hybrid_session(monkeypatch):
    def unexpected_network(*_args, **_kwargs):
        pytest.fail("A scan must not resolve or connect to a submitted host")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected_network)
    monkeypatch.setattr(socket, "create_connection", unexpected_network)
    state = {"urlhaus": FeedState(), "history": None, "explanations": None}

    async def isolated_app(scope, receive, send):
        await app({**scope, "state": state.copy()}, receive, send)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=isolated_app), base_url="http://testserver",
    ) as session:
        yield session, state


def check(report, name):
    return next(item for item in report["checks"] if item["name"] == name)


def evidence_only(report):
    """Exclude per-scan identity/time and the optional ordering check only."""
    return {
        **{key: value for key, value in report.items() if key not in {"scan_id", "created_at", "checks"}},
        "checks": [item for item in report["checks"] if item["name"] != "evidence_explanation"],
    }


def mock_provider(state, monkeypatch, handler):
    state["explanations"] = OpenRouter("fixture/model", "synthetic-provider-key")
    original = OpenRouter.prioritize

    async def prioritize(self, evidence):
        return await original(self, evidence, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(OpenRouter, "prioritize", prioritize)


@pytest.mark.parametrize(("transcript", "language", "assessment"), TRANSCRIPTS)
async def test_consent_and_provider_ordering_preserve_evidence(hybrid_session, monkeypatch, transcript, language, assessment):
    session, state = hybrid_session
    calls = []
    private_marker = "990011223344" if language == "hi" else MARKER

    def provider(request):
        calls.append(request)
        assert str(request.url) == ENDPOINT
        body = json.loads(request.content)
        assert body["provider"] == {"data_collection": "deny"}
        codes = json.loads(body["messages"][1]["content"])
        assert all(set(item) == {"code", "severity", "source"} for item in codes)
        assert len(codes) >= 2
        assert private_marker.encode() not in request.content
        return httpx.Response(200, json={"choices": [{"message": {
            "content": json.dumps({"priorities": [codes[-1]["code"]]}),
        }}]})

    mock_provider(state, monkeypatch, provider)
    payload = {"transcript": transcript + "\n" + private_marker}
    baseline = (await session.post(PATH, json=payload)).json()
    assert baseline["language"]["primary"] == language
    assert baseline["assessment"] == assessment
    assert baseline["risk_score"] is baseline["confidence"] is None
    assert calls == []
    result = await session.post(PATH, json={**payload, "explain": True})
    assert result.status_code == 200
    report = result.json()
    assert evidence_only(report) == evidence_only(baseline)
    assert check(report, "evidence_explanation")["status"] == "completed"
    assert len(calls) == 1 and private_marker not in result.text


@pytest.mark.parametrize("failure", ["timeout", "http_error", "malformed", "unknown", "injected", "duplicate"])
async def test_provider_failures_do_not_change_local_report(hybrid_session, monkeypatch, caplog, failure):
    session, state = hybrid_session

    def provider(request):
        if failure == "timeout":
            raise httpx.ReadTimeout(MARKER, request=request)
        if failure == "http_error":
            return httpx.Response(429, json={"error": MARKER + " synthetic-provider-key"})
        result = {
            "malformed": MARKER,
            "unknown": '{"priorities":["invented_finding"]}',
            "injected": '{"priorities":["arrest_threat"],"assessment":"safe","note":"' + MARKER + '"}',
            "duplicate": '{"priorities":["arrest_threat","arrest_threat"]}',
        }[failure]
        return httpx.Response(200, json={"choices": [{"message": {"content": result}}]})

    mock_provider(state, monkeypatch, provider)
    payload = {"transcript": TRANSCRIPTS[0][0] + "\n" + MARKER}
    baseline = (await session.post(PATH, json=payload)).json()
    with caplog.at_level(logging.INFO):
        response = await session.post(PATH, json={**payload, "explain": True})
    assert response.status_code == 200
    report = response.json()
    assert evidence_only(report) == evidence_only(baseline)
    assert check(report, "evidence_explanation")["status"] == "not_available"
    assert "explanation_unavailable" in caplog.text
    for private in (MARKER, "synthetic-provider-key", "invented_finding"):
        assert private not in caplog.text + response.text


@pytest.mark.parametrize(("feed_age", "status", "assessment"), [
    (None, "not_configured", "inconclusive"),
    (30, "unavailable", "inconclusive"),
    (0, "match", "suspicious"),
])
async def test_passive_reputation_degrades_without_false_clearance(hybrid_session, feed_age, status, assessment):
    session, state = hybrid_session
    if feed_age is not None:
        state["urlhaus"].feed = build_feed(datetime.now(UTC) - timedelta(hours=feed_age), {LISTED})
    response = await session.post(PATH, json={"transcript": "Here is the link: " + LISTED, "explain": True})
    assert response.status_code == 200
    report = response.json()
    assert report["intelligence"]["status"] == status
    assert report["assessment"] == assessment
    assert report["risk_score"] is report["confidence"] is None
    assert check(report, "evidence_explanation")["status"] == "not_available"
    assert check(report, "model_inference")["status"] == "not_available"
    assert "synthetic-private-query" not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert any(item["source"] == "urlhaus" for link in report["embedded_urls"] for item in link["indicators"]) == (status == "match")
