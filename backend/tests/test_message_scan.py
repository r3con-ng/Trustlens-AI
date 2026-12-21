import json
import socket

import pytest

pytestmark = pytest.mark.anyio
SCAN_PATH = "/api/v1/analyze/message"


@pytest.mark.parametrize(("text", "language", "assessment", "indicators"), [
    ("Hello, our meeting is tomorrow.", "en", "inconclusive", {}),
    ("आपका भुगतान प्राप्त हुआ है।", "hi", "inconclusive", {"payment_request": "low"}),
    ("कृपया अपना ओटीपी बताएं।", "hi", "suspicious", {"credential_request": "medium"}),
    ("OTP bhejo, jaldi.", "hinglish", "suspicious", {"urgency": "low", "credential_request": "medium"}),
    ("अपना OTP तुरंत भेजें।", "mixed", "suspicious", {"urgency": "low", "credential_request": "medium"}),
    ("OTP कभी शेयर न करें।", "mixed", "inconclusive", {"credential_request": "low"}),
    ("Never share your OTP.", "en", "inconclusive", {"credential_request": "low"}),
    ("We will send an OTP to your phone.", "en", "inconclusive", {"credential_request": "low"}),
    ("We'll send an OTP to your phone.", "en", "inconclusive", {"credential_request": "low"}),
    ("We will send an OTP, please share the OTP.", "en", "suspicious", {"credential_request": "medium"}),
    ("Your account will be blocked. Please pay immediately.", "en", "suspicious", {
        "urgency": "low", "account_threat": "low", "payment_request": "medium",
    }),
    ("Your job offer is ready. Pay the registration fee.", "en", "suspicious", {"recruitment_fee": "medium"}),
    ("No fee is required for this job.", "en", "inconclusive", {"recruitment_fee": "low"}),
    ("No registration fee is required.", "en", "inconclusive", {"payment_request": "low"}),
    ("Do not tell anyone, send me the OTP now.", "en", "suspicious", {"credential_request": "medium"}),
    ("Never share your OTP and do not share your screen.", "en", "inconclusive", {"credential_request": "low"}),
    ("Do not share your OTP and send money.", "en", "inconclusive", {"credential_request": "low"}),
    ("123 🙂", "unknown", "inconclusive", {}),
])
async def test_tactics_distinguish_requests_from_context(text, language, assessment, indicators, client):
    response = await client.post(SCAN_PATH, json={"text": text})
    assert response.status_code == 200
    report = response.json()
    assert report["scan_type"] == "message"
    assert report["language"]["primary"] == language
    assert report["assessment"] == assessment
    assert report["risk_score"] is report["confidence"] is None
    assert {indicator["name"]: indicator["severity"] for indicator in report["indicators"]} == indicators
    assert {check["name"]: check["status"] for check in report["checks"]} == {
        "message_patterns": "completed",
        "embedded_url_structure": "not_applicable",
        "reputation": "not_configured",
        "model_inference": "not_available",
    }


async def test_links_share_url_rules_and_do_not_echo_private_details_or_use_network(client, monkeypatch):
    def unexpected_network(*_args, **_kwargs):
        pytest.fail("Message analysis must not resolve or connect to the submitted host")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected_network)
    monkeypatch.setattr(socket, "create_connection", unexpected_network)
    url = "http://192.0.2.10/payment/private-path?otp=private-query#private-fragment"
    response = await client.post(SCAN_PATH, json={
        "text": f"Hello PRIVATE_MESSAGE_MARKER\nSee ({url}) and {url}. Email support@example.org.",
    })
    assert response.status_code == 200
    report = response.json()
    assert report["assessment"] == "suspicious"
    assert report["indicators"] == []
    assert len(report["embedded_urls"]) == 1
    embedded = report["embedded_urls"][0]
    original = (await client.post("/api/v1/analyze/url", json={"url": url})).json()
    assert embedded == {key: original[key] for key in ("target", "assessment", "indicators")}
    for private in ("PRIVATE_MESSAGE_MARKER", "private-path", "private-query", "private-fragment", "support@example.org"):
        assert private not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"]


async def test_link_coverage_reports_invalid_and_unchecked_addresses(client):
    addresses = ["https://example.com:65536/", "यहाँ देखें: उदाहरण.भारत।", "[https://[2001:db8::1]:8080/]"]
    addresses.extend(f"https://site{i}.example/" for i in range(4))
    response = await client.post(SCAN_PATH, json={"text": "\n".join(addresses)})
    report = response.json()
    assert len(report["embedded_urls"]) == 5
    assert report["language"]["primary"] == "hi"
    assert report["embedded_urls"][0]["target"]["hostname"].startswith("xn--")
    assert report["embedded_urls"][1]["target"] == {"hostname": "2001:db8::1", "port": 8080}
    checks = {check["name"]: check for check in report["checks"]}
    assert checks["embedded_url_structure"]["status"] == "partial"
    assert "Skipped: 2." in checks["embedded_url_structure"]["detail"]["en"]


@pytest.mark.parametrize(("body", "code"), [
    ({"text": "  \n  "}, "message_required"),
    ({"text": 123}, "invalid_request"),
    ({"text": "a" * 5001}, "message_too_long"),
    ({"text": "example", "extra": "private-extra"}, "invalid_request"),
])
async def test_invalid_input_has_stable_errors_without_echo(body, code, client):
    response = await client.post(SCAN_PATH, json=body)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == code
    assert "private-extra" not in response.text


async def test_body_limit_allows_full_unicode_input_but_rejects_oversized_requests(client):
    payload = json.dumps({"text": "😀" * 5000}, ensure_ascii=True)
    headers = {"Content-Type": "application/json"}
    assert (await client.post(SCAN_PATH, content=payload, headers=headers)).status_code == 200
    too_large = await client.post(SCAN_PATH, json={"text": "a" * (64 * 1024)})
    assert too_large.status_code == 413
    assert too_large.json()["detail"]["code"] == "request_too_large"
