import socket

import pytest

pytestmark = pytest.mark.anyio


async def test_email_checks_headers_links_and_attachment_metadata_without_opening_them(client, monkeypatch):
    def forbid_network(*_args, **_kwargs):
        pytest.fail("The scanner tried to resolve or connect to a submitted address")

    monkeypatch.setattr(socket, "getaddrinfo", forbid_network)
    monkeypatch.setattr(socket, "create_connection", forbid_network)
    source = """From: "public@example.org" <private-sender@mailer.example>
Reply-To: secret-reply@other.example
Authentication-Results: gateway.example; dmarc=fail; dkim=pass
Subject: Private subject
MIME-Version: 1.0
Content-Type: multipart/mixed; boundary="test-boundary"

--test-boundary
Content-Type: text/html; charset=utf-8

<img src="https://image.example/private-resource"><p>ओटीपी हमें तुरंत भेजें।</p>
<a href="https://test.example/path?private-cookie=123#secret">View details</a>
--test-boundary
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="private-file.docm"

attachment bytes not to be read
--test-boundary--"""
    response = await client.post("/api/v1/analyze/email", json={"email": source})
    assert response.status_code == 200
    report = response.json()
    assert report["scan_type"] == "email"
    assert report["assessment"] == "suspicious"
    assert report["sender_domain"] == "mailer.example"
    assert report["attachment_count"] == 1
    assert {item["target"]["hostname"] for item in report["embedded_urls"]} == {"test.example"}
    assert {"display_address_mismatch", "reply_to_mismatch", "mail_auth_failure", "active_attachment", "credential_request"} <= {
        item["name"] for item in report["indicators"]
    }
    for private in ("private-sender", "secret-reply", "Private subject", "private-cookie", "private-resource", "private-file", "attachment bytes"):
        assert private not in response.text


@pytest.mark.parametrize("source", ["Send me your OTP immediately.", "ओटीपी हमें तुरंत भेजें।"])
async def test_email_body_without_headers_is_supported(client, source):
    response = await client.post("/api/v1/analyze/email", json={"email": source})
    assert response.status_code == 200
    assert response.json()["assessment"] == "suspicious"
    assert response.json()["sender_domain"] is None


@pytest.mark.parametrize(("value", "kind", "host"), [
    ("https://example.test/private-path?secret=value", "url", "example.test"),
    ("upi://pay?pa=privatepayee@bank&am=1000", "payment", None),
    ("WIFI:S:secret;T:WPA;P:password;;", "other", None),
    ("https://", "invalid_url", None),
])
async def test_qr_report_never_echoes_original_payload(client, value, kind, host):
    response = await client.post("/api/v1/analyze/qr", json={"payload": value})
    assert response.status_code == 200
    report = response.json()
    assert report["payload_type"] == kind
    assert report["assessment"] == "inconclusive"
    assert report["target"] == ({"hostname": host, "port": None} if host else None)
    assert all(secret not in response.text for secret in ("private-path", "secret=value", "privatepayee", "WIFI:S"))


@pytest.mark.parametrize(("scanner", "field", "max_length"), [("email", "email", 48_000), ("qr", "payload", 4096)])
async def test_extended_input_limits_are_localized_error_codes(client, scanner, field, max_length):
    path = f"/api/v1/analyze/{scanner}"
    empty = await client.post(path, json={field: "\t "})
    long = await client.post(path, json={field: "a" * (max_length + 1)})
    assert empty.status_code == long.status_code == 422
    assert empty.json()["detail"]["code"] == f"{scanner}_required"
    assert long.json()["detail"]["code"] == f"{scanner}_too_long"
