import json
import logging

import httpx
import pytest

from backend.app.explanations import ENDPOINT, OpenRouter
from backend.app.limits import EXPLANATION_LIMIT, HISTORY_LIMIT, RequestLimits
from backend.app.main import app, lifespan

pytestmark = pytest.mark.anyio
SCAN_URL = "/api/v1/analyze/url"
SCAN_CALL = "/api/v1/analyze/call-transcript"
EXAMPLE = {"url": "http://member:private-password@example.test/private?token=private-token", "explain": True}
CALL_EXAMPLE = {
    "transcript": "Caller: PRIVATE_TRANSCRIPT_MARKER I am from the CBI. You will be arrested unless you pay. Do not tell anyone.",
    "explain": True,
}


def explanation_check(report):
    return next(item for item in report["checks"] if item["name"] == "evidence_explanation")


@pytest.fixture
def mock_openrouter(running_client, monkeypatch):
    session, state = running_client
    state["explanations"] = OpenRouter("test/provider-model", "test-provider-key")
    prioritize = OpenRouter.prioritize

    def use_provider(handler):
        async def request(self, evidence):
            return await prioritize(self, evidence, transport=httpx.MockTransport(handler))

        monkeypatch.setattr(OpenRouter, "prioritize", request)
        return session

    return use_provider


async def test_explanations_are_opt_in_and_only_send_known_codes(mock_openrouter):
    requests = []

    def provider(request):
        requests.append(request)
        assert str(request.url) == ENDPOINT
        assert request.headers["Authorization"] == "Bearer test-provider-key"
        body = json.loads(request.content)
        assert body["model"] == "test/provider-model" and "models" not in body
        codes = json.loads(body["messages"][1]["content"])
        assert {tuple(sorted(item)) for item in codes} == {("code", "severity", "source")}
        assert {item["code"] for item in codes} == {"embedded_userinfo", "unencrypted_connection"}
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"priorities":["embedded_userinfo"]}'}}]})

    session = mock_openrouter(provider)
    baseline = (await session.post(SCAN_URL, json={"url": EXAMPLE["url"]})).json()
    assert requests == []
    report = (await session.post(SCAN_URL, json=EXAMPLE)).json()
    assert report["assessment"] == baseline["assessment"] == "suspicious"
    assert report["indicators"] == baseline["indicators"]
    assert report["recommendations"] == baseline["recommendations"]
    assert explanation_check(report)["status"] == "completed"
    assert explanation_check(report)["detail"]["en"].startswith("Review first: ")
    assert len(requests) == 1
    for private in ("example.test", "private-password", "private-token"):
        assert private.encode() not in requests[0].content


async def test_call_transcript_explanation_sends_only_evidence_codes(mock_openrouter):
    requests = []

    def provider(request):
        requests.append(request)
        body = json.loads(request.content)
        assert body["model"] == "test/provider-model"
        evidence = json.loads(body["messages"][1]["content"])
        assert {tuple(sorted(item)) for item in evidence} == {("code", "severity", "source")}
        assert {"authority_claim", "arrest_threat", "secrecy_pressure", "payment_request"} <= {
            item["code"] for item in evidence
        }
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"priorities":["secrecy_pressure"]}'}}]})

    response = await mock_openrouter(provider).post(SCAN_CALL, json=CALL_EXAMPLE)
    report = response.json()
    assert report["assessment"] == "suspicious"
    assert explanation_check(report)["status"] == "completed"
    assert len(requests) == 1
    assert b"PRIVATE_TRANSCRIPT_MARKER" not in requests[0].content
    assert "PRIVATE_TRANSCRIPT_MARKER" not in response.text


@pytest.mark.parametrize("content", ["not json", '{"priorities":["unknown"]}', '{"priorities":["arrest_threat","arrest_threat"]}'])
async def test_call_transcript_provider_failure_keeps_deterministic_fallback(mock_openrouter, content):
    session = mock_openrouter(
        lambda request: httpx.Response(200, json={"choices": [{"message": {"content": content}}]}),
    )
    baseline = (await session.post(SCAN_CALL, json={"transcript": CALL_EXAMPLE["transcript"]})).json()
    response = await session.post(SCAN_CALL, json=CALL_EXAMPLE)
    assert response.status_code == 200
    report = response.json()
    assert report["assessment"] == baseline["assessment"] == "suspicious"
    assert report["indicators"] == baseline["indicators"]
    assert explanation_check(report)["status"] == "not_available"
    assert "PRIVATE_TRANSCRIPT_MARKER" not in response.text


@pytest.mark.parametrize("result", [429, "timeout", "oversized", '{"priorities":["unknown"]}',
                                    '{"priorities":["embedded_userinfo","embedded_userinfo"]}',
                                    '{"priorities":["embedded_userinfo"],"assessment":"safe"}'])
async def test_provider_failure_preserves_local_report(mock_openrouter, result):
    def provider(request):
        if result == "timeout":
            raise httpx.ReadTimeout("deadline", request=request)
        if isinstance(result, int):
            return httpx.Response(result)
        if result == "oversized":
            return httpx.Response(200, content=b" " * (16 * 1024 + 1))
        return httpx.Response(200, json={"choices": [{"message": {"content": result}}]})

    response = await mock_openrouter(provider).post(SCAN_URL, json=EXAMPLE)
    assert response.status_code == 200
    assert response.json()["assessment"] == "suspicious"
    assert explanation_check(response.json())["status"] == "not_available"
    assert "private-password" not in response.text and "private-token" not in response.text


async def test_streamed_provider_error_preserves_local_report(mock_openrouter):
    def provider(request):
        # Real HTTP errors arrive as closed streams; only a buffered body can be logged.
        return httpx.Response(
            429,
            headers={"content-type": "application/json"},
            stream=httpx.ByteStream(b'{"error":{"message":"rate limited"}}'),
            request=request,
        )

    response = await mock_openrouter(provider).post(SCAN_URL, json=EXAMPLE)
    assert response.status_code == 200
    assert explanation_check(response.json())["status"] == "not_available"


async def test_explanation_budget_skips_reports_with_too_few_findings(mock_openrouter):
    calls = 0

    def provider(_request):
        nonlocal calls
        calls += 1
        return httpx.Response(429)

    session = mock_openrouter(provider)
    for _ in range(EXPLANATION_LIMIT + 1):
        result = await session.post(SCAN_URL, json={"url": "https://example.test/", "explain": True})
        assert explanation_check(result.json())["status"] == "not_applicable"
    for _ in range(EXPLANATION_LIMIT + 1):
        result = await session.post(SCAN_URL, json=EXAMPLE)
        assert result.status_code == 200
        assert explanation_check(result.json())["status"] == "not_available"
    assert calls == EXPLANATION_LIMIT


async def test_multiple_models_are_tried_in_order_until_one_answers(running_client, monkeypatch):
    session, state = running_client
    state["explanations"] = OpenRouter("free/one:free,free/two:free", "test-provider-key")
    payloads = []
    original = OpenRouter.prioritize

    def handler(request):
        payloads.append(json.loads(request.content))
        if len(payloads) == 1:
            return httpx.Response(429, json={"error": {"message": "rate limited"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"priorities":["unencrypted_connection"]}'}}]})

    async def request(self, evidence, *, transport=None):
        return await original(self, evidence, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(OpenRouter, "prioritize", request)
    report = (await session.post(SCAN_URL, json=EXAMPLE)).json()
    assert explanation_check(report)["status"] == "completed"
    assert [body["model"] for body in payloads] == ["free/one:free", "free/two:free"]
    assert all("models" not in body and body["provider"] == {"data_collection": "deny"} for body in payloads)
    assert "free/two:free" in explanation_check(report)["detail"]["en"]


async def test_openrouter_configuration_rejects_paid_models_and_accepts_free_models(monkeypatch):
    monkeypatch.setenv("TRUSTLENS_MODELS", "off")
    monkeypatch.setenv("TRUSTLENS_URLHAUS_CSV", "")
    monkeypatch.setenv("TRUSTLENS_DATABASE_URL", "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-provider-key")
    monkeypatch.setenv("TRUSTLENS_OPENROUTER_MODEL", "provider/paid-model")

    async with lifespan(app) as state:
        assert state["explanations"] is None

    monkeypatch.setenv("TRUSTLENS_OPENROUTER_MODEL", "free/one:free,free/two:free")
    async with lifespan(app) as state:
        assert state["explanations"] is not None
        assert state["explanations"].models == ["free/one:free", "free/two:free"]


async def test_ip_and_history_limits_return_retry_after(running_client, monkeypatch):
    session, state = running_client
    now = state["limits"].started
    monkeypatch.setattr("backend.app.limits.monotonic", lambda: now)
    state["limits"] = RequestLimits(api_limit=2)
    assert (await session.get("/api/v1/health")).status_code == 200
    assert (await session.get("/api/v1/health")).status_code == 200
    blocked = await session.get("/api/v1/health")
    assert (blocked.status_code, blocked.json()["detail"]["code"], blocked.headers["Retry-After"]) == (429, "rate_limited", "60")
    now += 61
    assert (await session.get("/api/v1/health")).status_code == 200

    state["limits"] = RequestLimits()
    state["history"] = None
    headers = {"Authorization": "Bearer " + "01" * 32}
    for _ in range(HISTORY_LIMIT):
        assert (await session.get("/api/v1/scans", headers=headers)).status_code == 503
    blocked = await session.get("/api/v1/scans", headers=headers)
    assert (blocked.status_code, blocked.headers["Retry-After"]) == (429, "60")
    assert (await session.get("/api/v1/health")).status_code == 200


async def test_unexpected_error_reports_only_type_and_request_id(client, monkeypatch, caplog):
    def fail(*_args):
        raise RuntimeError("submitted-private-content")

    monkeypatch.setattr("backend.app.orchestrator.detect", fail)
    with caplog.at_level(logging.INFO, logger="uvicorn.error.trustlens"):
        response = await client.post(SCAN_URL, json={"url": "example.test/submitted-private-content"})
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "service_unavailable"
    assert response.headers["X-Request-ID"] in caplog.text
    assert "submitted-private-content" not in caplog.text + response.text
