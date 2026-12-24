import socket

import pytest

pytestmark = pytest.mark.anyio
SCAN_PATH = "/api/v1/analyze/url"


async def test_discovery_endpoints_and_openapi_contract(client):
    health = await client.get("/api/v1/health")
    capabilities = await client.get("/api/v1/capabilities")
    assert health.json() == {"status": "ok"}
    assert capabilities.json() == {
        "schema_version": "1.0", "scanners": ["url", "message", "call-transcript", "email", "qr"],
        "providers": [], "models": [], "history": False, "explanations": False,
        "audio_transcription": "not_available",
    }
    assert health.headers["x-request-id"] != capabilities.headers["x-request-id"]
    spec = (await client.get("/openapi.json")).json()
    operation = spec["paths"][SCAN_PATH]["post"]
    assert "requestBody" in operation
    assert {"200", "413", "422"} <= operation["responses"].keys()


async def test_ordinary_address_is_inconclusive_and_sensitive_components_are_not_echoed(client):
    response = await client.post(SCAN_PATH, json={
        "url": "  Example.COM./help?payment=private-query-token#private-fragment  ",
    })
    assert response.status_code == 200
    report = response.json()
    assert report["target"] == {"hostname": "example.com", "port": None}
    assert report["assessment"] == "inconclusive"
    assert report["indicators"] == []
    assert report["risk_score"] is report["confidence"] is None
    assert set(report["summary"]) == {"en", "hi"}
    assert report["models"] == []
    assert report["intelligence"] == {"status": "not_configured", "sources": []}
    assert {check["name"]: check["status"] for check in report["checks"]} == {
        "link_structure": "completed",
        "reputation": "not_configured",
        "model_inference": "not_available",
    }
    assert "private-query-token" not in response.text
    assert "private-fragment" not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"]


@pytest.mark.parametrize(("url", "hostname", "assessment", "signals"), [
    (
        "http://192.0.2.10/payment", "192.0.2.10", "suspicious",
        {"ip_address_host", "unencrypted_connection", "sensitive_action_words"},
    ),
    (
        "https://[2001:db8::1]:8080/", "2001:db8::1", "inconclusive",
        {"ip_address_host", "unusual_port"},
    ),
    (
        "//bücher.example/", "xn--bcher-kva.example", "inconclusive",
        {"internationalized_domain"},
    ),
    (
        "https://xn--bcher-kva.example:443/", "xn--bcher-kva.example", "inconclusive",
        {"internationalized_domain"},
    ),
    (
        f"http://help.member.service.example.com/%76erify/{'x' * 100}",
        "help.member.service.example.com", "inconclusive",
        {"many_hostname_labels", "unencrypted_connection", "sensitive_action_words", "long_url"},
    ),
    ("https://bit.ly/demo", "bit.ly", "inconclusive", {"shortened_link"}),
    ("https://bit.ly.example/demo/accounting", "bit.ly.example", "inconclusive", set()),
])
async def test_address_rules_preserve_context(url, hostname, assessment, signals, client):
    response = await client.post(SCAN_PATH, json={"url": url})
    assert response.status_code == 200
    report = response.json()
    assert report["target"]["hostname"] == hostname
    assert report["assessment"] == assessment
    assert {indicator["name"] for indicator in report["indicators"]} == signals


async def test_analyzer_reports_the_actual_host_without_using_the_network(client, monkeypatch):
    def unexpected_network(*_args, **_kwargs):
        pytest.fail("URL analysis must not resolve or connect to the submitted host")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected_network)
    monkeypatch.setattr(socket, "create_connection", unexpected_network)
    response = await client.post(SCAN_PATH, json={
        "url": "https://example.com:private-password@127.0.0.1/private-path",
    })
    assert response.status_code == 200
    report = response.json()
    assert report["target"]["hostname"] == "127.0.0.1"
    assert report["assessment"] == "suspicious"
    assert "embedded_userinfo" in {indicator["name"] for indicator in report["indicators"]}
    assert "private-password" not in response.text
    assert "private-path" not in response.text
    assert "example.com" not in response.text


@pytest.mark.parametrize("url", [
    "",
    " ",
    "https://",
    "http:example.com",
    "ftp://example.com",
    "name@example.com",
    "example.com:65536",
    "https://example..com/",
    "https://[2001:db8::1]example.com/",
    "https://example.com/a\\b",
    "https://example.com/a\nb",
    "https://127.1/",
])
async def test_invalid_addresses_return_stable_errors_without_echoing_the_input(url, client):
    response = await client.post(SCAN_PATH, json={"url": url})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_url"


@pytest.mark.parametrize("payload", [{}, {"url": 42}, {"url": "example.com", "extra": "private-field"}])
async def test_schema_errors_do_not_echo_private_values(payload, client):
    response = await client.post(SCAN_PATH, json=payload)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_request"
    assert "private-field" not in response.text


async def test_url_length_and_streamed_request_size_are_bounded(client):
    prefix = "example.com/"
    boundary = prefix + "a" * (2048 - len(prefix))
    assert (await client.post(SCAN_PATH, json={"url": boundary})).status_code == 200
    too_long = await client.post(SCAN_PATH, json={"url": boundary + "a"})
    assert too_long.status_code == 422
    assert too_long.json()["detail"]["code"] == "url_too_long"

    async def oversized_body():
        yield b'{"url":"'
        for _ in range(3):
            yield b"x" * (12 * 1024)
        yield b'"}'

    response = await client.post(SCAN_PATH, content=oversized_body(), headers={"Content-Type": "application/json"})
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "request_too_large"


async def test_invalid_json_has_a_stable_error_code(client):
    response = await client.post(SCAN_PATH, content=b'{"url":', headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_request"
