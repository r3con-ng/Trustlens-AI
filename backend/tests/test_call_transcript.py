import json
import socket

import pytest

from backend.app.api.schemas import MAX_TRANSCRIPT_LENGTH

pytestmark = pytest.mark.anyio
SCAN_PATH = "/api/v1/analyze/call-transcript"


@pytest.mark.parametrize(("transcript", "language", "assessment", "indicators"), [
    ("Caller: Hello, the meeting starts at noon.\nRecipient: Thanks.", "en", "inconclusive", {}),
    (
        "Caller: I'm from your bank. Never tell anyone about this OTP. Do not share your screen.",
        "en", "inconclusive", {"credential_request": "low", "authority_claim": "low"},
    ),
    ("You may share your screen during the meeting.", "en", "inconclusive", {"remote_access_request": "medium"}),
    (
        "Caller: You will be arrested unless you pay.\nCaller: Do not tell anyone about this call.",
        "en", "suspicious", {"arrest_threat": "low", "payment_request": "medium", "secrecy_pressure": "low"},
    ),
    (
        "मैं पुलिस से बोल रहा हूँ। आपको गिरफ़्तार किया जाएगा। किसी को इस कॉल के बारे में मत बताइए।",
        "hi", "suspicious", {"authority_claim": "low", "arrest_threat": "low", "secrecy_pressure": "low"},
    ),
    (
        "Bank se bol raha hoon. Abhi screen share karo.",
        "hinglish", "suspicious", {"authority_claim": "low", "urgency": "low", "remote_access_request": "medium"},
    ),
    (
        "Caller: आपका खाता बंद हो जाएगा। Move your savings into a safe account.",
        "mixed", "suspicious", {"account_threat": "low", "safe_account_transfer": "medium"},
    ),
    ("Don't transfer money to a safe account.", "en", "inconclusive", {"payment_request": "low"}),
    ("Caller: No registration fee is required.", "en", "inconclusive", {"payment_request": "low"}),
    ("123 🙂", "unknown", "inconclusive", {}),
])
async def test_call_tactics_and_context(transcript, language, assessment, indicators, client):
    response = await client.post(SCAN_PATH, json={"transcript": transcript})
    assert response.status_code == 200
    report = response.json()
    assert report["scan_type"] == "call_transcript"
    assert report["language"]["primary"] == language
    assert report["assessment"] == assessment
    assert report["risk_score"] is report["confidence"] is None
    assert {indicator["name"]: indicator["severity"] for indicator in report["indicators"]} == indicators
    assert {check["name"]: check["status"] for check in report["checks"]} == {
        "call_transcript_patterns": "completed",
        "embedded_url_structure": "not_applicable",
        "reputation": "not_configured",
        "model_inference": "not_available",
    }
    assert set(report["summary"]) == {"en", "hi"}
    assert any("verify the caller's identity" in item["en"] for item in report["limitations"])


async def test_embedded_links_are_passive_and_report_omits_private_text(client, monkeypatch):
    def unexpected_network(*_args, **_kwargs):
        pytest.fail("Transcript analysis must not resolve or connect to the submitted host")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected_network)
    monkeypatch.setattr(socket, "create_connection", unexpected_network)
    url = "https://example.com:private-userinfo@192.0.2.10/private-path?ref=private-query#private-fragment"
    response = await client.post(SCAN_PATH, json={"transcript": f"Caller: Check {url}\nMe: private-transcript-marker"})
    assert response.status_code == 200
    report = response.json()
    assert report["assessment"] == "suspicious"
    embedded, = report["embedded_urls"]
    assert embedded["target"] == {"hostname": "192.0.2.10", "port": None}
    assert embedded["assessment"] == "suspicious"
    assert "embedded_userinfo" in {indicator["id"] for indicator in embedded["indicators"]}
    assert all(secret not in response.text for secret in (
        "private-userinfo", "private-path", "private-query", "private-fragment", "private-transcript-marker",
    ))
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"]


@pytest.mark.parametrize(("payload", "code"), [
    ({"transcript": " \n\t "}, "transcript_required"),
    ({"transcript": "a" * (MAX_TRANSCRIPT_LENGTH + 1)}, "transcript_too_long"),
    ({"transcript": 123}, "invalid_request"),
    ({"audio": "private-audio-marker"}, "invalid_request"),
])
async def test_text_only_validation(payload, code, client):
    response = await client.post(SCAN_PATH, json=payload)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == code
    assert "private-audio-marker" not in response.text


async def test_size_limit_accepts_full_length_unicode_json(client):
    body = json.dumps({"transcript": "🙂" * MAX_TRANSCRIPT_LENGTH}, ensure_ascii=True)
    headers = {"Content-Type": "application/json"}
    assert (await client.post(SCAN_PATH, content=body, headers=headers)).status_code == 200
    too_large = await client.post(SCAN_PATH, json={"transcript": "a" * (128 * 1024)})
    assert too_large.status_code == 413
    assert too_large.json()["detail"]["code"] == "request_too_large"
