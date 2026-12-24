import json
import socket

import pytest

from backend.app.api.schemas import MAX_AUDIO_BYTES, MAX_TRANSCRIPT_LENGTH

pytestmark = pytest.mark.anyio
INTAKE_PATH = "/api/v1/audio/intake"

WAV = b"RIFF\x00\x00\x00\x00WAVEfmt " + b"\x10\x00\x00\x00" + b"\x00" * 100
ID3_MP3 = b"ID3\x03\x00\x00\x00\x00\x00\x10" + b"\x00" * 100
FRAME_MP3 = b"\xff\xfb\x90\x00" + b"\x00" * 100
OGG = b"OggS" + b"\x00" * 24 + b"\x01vorbis" + b"\x00" * 100
FLAC = b"fLaC" + b"\x00" * 100
M4A = b"\x00\x00\x00\x20ftypM4A " + b"\x00" * 100
WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 10 + b"webm" + b"A_OPUS" + b"\x00" * 100


def upload(data: bytes, filename: str = "call.wav", mime: str = "audio/wav", consent: str = "true", **extra):
    return {
        "data": {"consent": consent, **extra},
        "files": {"audio": (filename, data, mime)},
    }


@pytest.mark.parametrize(("data", "filename", "mime", "expected"), [
    (WAV, "call.wav", "audio/wav", "wav"),
    (ID3_MP3, "call.mp3", "audio/mpeg", "mp3"),
    (FRAME_MP3, "call.mp3", "audio/mpeg", "mp3"),
    (OGG, "call.ogg", "audio/ogg", "ogg"),
    (OGG, "call.opus", "audio/opus", "ogg"),
    (FLAC, "call.flac", "audio/flac", "flac"),
    (M4A, "call.m4a", "audio/mp4", "m4a"),
    (WEBM, "call.webm", "audio/webm", "webm"),
])
async def test_valid_audio_containers_validate_without_transcribing(client, monkeypatch, data, filename, mime, expected):
    def forbid_network(*_args, **_kwargs):
        pytest.fail("Audio intake must never resolve or connect to a submitted host")

    monkeypatch.setattr(socket, "getaddrinfo", forbid_network)
    monkeypatch.setattr(socket, "create_connection", forbid_network)
    response = await client.post(INTAKE_PATH, **upload(data, filename, mime))
    assert response.status_code == 200
    report = response.json()
    assert report["schema_version"] == "1.0"
    assert report["scan_type"] == "audio"
    assert report["validation"] == {"format": expected, "size_bytes": len(data), "consent": True}
    assert report["transcription"]["status"] == "not_available"
    assert set(report["transcription"]["detail"]) == {"en", "hi"}
    assert "not available" in report["transcription"]["detail"]["en"]
    assert "नहीं" in report["transcription"]["detail"]["hi"]
    assert report["transcript_analysis"] is None
    assert "assessment" not in report
    assert "risk_score" not in report
    assert "indicators" not in report
    assert "transcript" not in report
    assert {check["name"]: check["status"] for check in report["checks"]} == {
        "audio_validation": "completed", "local_transcription": "not_available",
    }
    assert all("private" not in response.text for private in ("private-audio-marker", "private-file.wav"))
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"]


@pytest.mark.parametrize(("data", "filename", "mime", "code"), [
    (b"", "call.wav", "audio/wav", "audio_empty"),
    (b"RIFF", "call.wav", "audio/wav", "audio_unsupported"),
    (WAV, "call.wav", "application/octet-stream", None),
    (b"<html>private-audio-marker</html>" + b"\x00" * 100, "call.wav", "audio/wav", "audio_unsupported"),
    (b"\x7fELF" + b"\x00" * 100, "call.wav", "audio/wav", "audio_unsupported"),
    (b"%PDF-1.7" + b"\x00" * 100, "call.pdf", "application/pdf", "audio_unsupported"),
    (b"PK\x03\x04" + b"\x00" * 100, "call.zip", "application/zip", "audio_unsupported"),
    (b"\x89PNG\r\n\x1a\n" + b"\x00" * 100, "call.png", "image/png", "audio_unsupported"),
    (WAV, "call.exe", "audio/wav", "audio_unsupported"),
    (ID3_MP3, "call.wav", "audio/wav", "audio_unsupported"),
    (WAV, "call.wav", "image/png", "audio_unsupported"),
    (WAV + b"\x00" * (MAX_AUDIO_BYTES + 1), "call.wav", "audio/wav", "audio_too_large"),
])
async def test_file_validation_rejects_malformed_or_oversized_uploads(client, data, filename, mime, code):
    response = await client.post(INTAKE_PATH, **upload(data, filename, mime))
    if code is None:
        assert response.status_code == 200
        assert response.json()["validation"]["format"] == "wav"
    else:
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == code
    assert "private-audio-marker" not in response.text


@pytest.mark.parametrize("fields", [
    {"consent": "false"},
    {"consent": "1"},
    {},
])
async def test_explicit_consent_is_required(client, fields):
    response = await client.post(INTAKE_PATH, data=fields, files={"audio": ("call.wav", WAV, "audio/wav")})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "consent_required"


@pytest.mark.parametrize(("kwargs", "code"), [
    ({"files": {"consent": (None, "true")}}, "audio_required"),
    ({"data": {"consent": "true"}, "files": {"transcript": ("note.txt", b"hello", "text/plain")}}, "audio_required"),
    ({"data": {"consent": "true"}, "files": [("audio", ("a.wav", WAV, "audio/wav")), ("audio", ("b.wav", WAV, "audio/wav"))]}, "invalid_request"),
    ({"data": {"consent": "true", "explain": "true"}, "files": {"audio": ("call.wav", WAV, "audio/wav")}}, "invalid_request"),
    ({"data": {"consent": "true", "save_report": "true"}, "files": {"audio": ("call.wav", WAV, "audio/wav")}}, "invalid_request"),
    ({"data": {"consent": ["true", "true"]}, "files": {"audio": ("call.wav", WAV, "audio/wav")}}, "consent_required"),
])
async def test_form_contract_is_strict(client, kwargs, code):
    response = await client.post(INTAKE_PATH, **kwargs)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == code


async def test_non_multipart_request_and_oversized_body_are_rejected(client):
    plain = await client.post(INTAKE_PATH, content=json.dumps({"consent": True}), headers={"Content-Type": "application/json"})
    assert plain.status_code == 422
    assert plain.json()["detail"]["code"] == "invalid_request"
    huge = await client.post(INTAKE_PATH, data={"consent": "true"}, files={"audio": ("call.wav", b"a" * (MAX_AUDIO_BYTES + 128 * 1024), "audio/wav")})
    assert huge.status_code == 413
    assert huge.json()["detail"]["code"] == "request_too_large"


async def test_capabilities_disclose_unavailable_audio_transcription(client):
    caps = (await client.get("/api/v1/capabilities")).json()
    assert caps["audio_transcription"] == "not_available"


@pytest.mark.parametrize(("transcript", "code"), [
    ("  \t ", "transcript_required"),
    ("a" * (MAX_TRANSCRIPT_LENGTH + 1), "transcript_too_long"),
])
async def test_supplied_transcript_validation(client, transcript, code):
    response = await client.post(INTAKE_PATH, data={"consent": "true", "transcript": transcript}, files={"audio": ("call.wav", WAV, "audio/wav")})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == code


async def test_existing_transcript_analyzer_runs_only_on_user_supplied_text(client):
    transcript = "Caller: I am from the bank. You will be arrested unless you transfer your savings to a safe account."
    response = await client.post(INTAKE_PATH, data={"consent": "true", "transcript": transcript}, files={"audio": ("private-file.wav", WAV, "audio/wav")})
    assert response.status_code == 200
    report = response.json()
    assert report["transcription"]["status"] == "not_available"
    assert report["validation"] == {"format": "wav", "size_bytes": len(WAV), "consent": True}
    analysis = report["transcript_analysis"]
    assert analysis["scan_type"] == "call_transcript"
    assert analysis["assessment"] == "suspicious"
    assert "authority_claim" in {item["name"] for item in analysis["indicators"]}
    assert "arrest_threat" in {item["name"] for item in analysis["indicators"]}
    assert {check["name"]: check["status"] for check in analysis["checks"]}["model_inference"] == "not_available"
    assert "private-file.wav" not in response.text
    assert "private-audio-marker" not in response.text
    assert response.headers["cache-control"] == "no-store"
