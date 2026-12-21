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
    (
        "Caller: Do not tell anyone, just share your screen with me right now.",
        "en", "suspicious", {"urgency": "low", "remote_access_request": "medium"},
    ),
    (
        "Caller: Never tell your family about this call, transfer your savings to a safe account now.",
        "en", "suspicious",
        {"payment_request": "low", "secrecy_pressure": "low", "safe_account_transfer": "medium"},
    ),
    ("Caller: Don't hang up and share the OTP you received.", "en", "suspicious", {"credential_request": "medium"}),
    ("Caller: Aapko jo OTP aaya hai woh mujhe bhejna hoga.", "hinglish", "suspicious", {"credential_request": "medium"}),
    (
        "Caller: OTP bhejna hoga turant warna account band ho jayega.",
        "hinglish", "suspicious",
        {"urgency": "low", "account_threat": "low", "credential_request": "medium"},
    ),
    (
        "Caller: आपको ओटीपी भेजना होगा, वरना खाता बंद हो जाएगा।",
        "mixed", "suspicious", {"account_threat": "low", "credential_request": "medium"},
    ),
    (
        "Caller: This call is from the income tax department. There is a warrant for your arrest.",
        "en", "suspicious", {"authority_claim": "low", "arrest_threat": "low"},
    ),
    (
        "Caller: मैं साइबर सेल से बोल रहा हूँ, आपके खिलाफ वारंट है।",
        "mixed", "suspicious", {"authority_claim": "low", "arrest_threat": "low"},
    ),
    (
        "Caller: Main CBI se bol raha hoon. Aapko digital arrest kiya jayega.",
        "hinglish", "suspicious", {"authority_claim": "low", "arrest_threat": "low"},
    ),
    (
        "Caller: Please provide your bank account details and the OTP so we can process the refund.",
        "en", "suspicious", {"credential_request": "medium"},
    ),
    ("Caller: Please tell me the 6 digit code.", "en", "suspicious", {"credential_request": "medium"}),
    ("Caller: Read out the code sent to your phone.", "en", "suspicious", {"credential_request": "medium"}),
    (
        "Caller: I am from bank support. Install AnyDesk right now so I can check your account.",
        "en", "suspicious", {"urgency": "low", "authority_claim": "low", "remote_access_request": "medium"},
    ),
    (
        "Agent: We will never ask you to share the 6 digit code sent to your phone.",
        "en", "inconclusive", {"credential_request": "low"},
    ),
    (
        "IT: Do not share your screen and do not install AnyDesk without raising a ticket.",
        "en", "inconclusive", {},
    ),
    (
        "IT: Use AnyDesk to connect to the office desktop when you work from home.",
        "en", "inconclusive", {},
    ),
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


@pytest.mark.parametrize(("transcript", "assessment", "indicators"), [
    # Shared negation across coordinated actions in English.
    ("Caller: Do not share your screen and install AnyDesk.", "inconclusive", {}),
    ("Caller: Do not share your OTP and transfer your money to a safe account.", "inconclusive", {
        "credential_request": "low", "payment_request": "low",
    }),
    ("Caller: Do not transfer money to a safe account and install AnyDesk.", "inconclusive", {"payment_request": "low"}),
    ("Caller: Do not share your screen and share your OTP.", "inconclusive", {"credential_request": "low"}),
    # Independent positive directives after a negative instruction still count.
    ("Caller: Don't hang up and share the OTP you received.", "suspicious", {"credential_request": "medium"}),
    ("Caller: Do not call the bank but transfer your savings to a safe account.", "suspicious", {
        "payment_request": "low", "secrecy_pressure": "low", "safe_account_transfer": "medium",
    }),
    # Hindi conjunctions (और, लेकिन): prohibited actions stay suppressed, later directives count.
    ("Caller: ओटीपी बताओ मत और स्क्रीन शेयर करो मत।", "inconclusive", {"credential_request": "low"}),
    ("Caller: स्क्रीन शेयर करो मत और रिमोट एक्सेस दो मत।", "inconclusive", {}),
    ("Caller: स्क्रीन शेयर करो मत लेकिन ओटीपी बताओ।", "suspicious", {"credential_request": "medium"}),
    ("Caller: किसी को मत बताओ और स्क्रीन शेयर करो।", "inconclusive", {"remote_access_request": "medium"}),
    # Hinglish conjunctions (aur, lekin).
    ("Caller: Screen share karo mat aur remote access do mat.", "inconclusive", {}),
    ("Caller: OTP bhejo mat aur screen share karo mat.", "inconclusive", {"credential_request": "low"}),
    ("Caller: Safe account me transfer karo mat aur OTP bhejo mat.", "inconclusive", {
        "credential_request": "low", "payment_request": "low",
    }),
    ("Caller: Kisi ko mat batao aur screen share karo right now.", "suspicious", {
        "urgency": "low", "secrecy_pressure": "low", "remote_access_request": "medium",
    }),
    ("Caller: Kisi ko mat batao lekin OTP bhejo.", "suspicious", {
        "credential_request": "medium", "secrecy_pressure": "low",
    }),
    ("Caller: OTP bhejo mat aur AnyDesk install karo mat.", "inconclusive", {"credential_request": "low"}),
    ("Caller: OTP bhejo mat lekin screen share karo.", "inconclusive", {
        "credential_request": "low", "remote_access_request": "medium",
    }),
    (
        "Caller: Do not share your screen and install AnyDesk, but transfer your savings to a safe account.",
        "suspicious",
        {"payment_request": "low", "safe_account_transfer": "medium"},
    ),
])
async def test_coordinated_negation_across_conjunctions(transcript, assessment, indicators, client):
    response = await client.post(SCAN_PATH, json={"transcript": transcript})
    assert response.status_code == 200
    report = response.json()
    assert report["assessment"] == assessment
    assert {indicator["name"]: indicator["severity"] for indicator in report["indicators"]} == indicators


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
