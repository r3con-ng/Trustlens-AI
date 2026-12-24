import asyncio
import json
import logging
from datetime import UTC, datetime
from hmac import compare_digest
from os import getenv
from typing import Annotated
from uuid import uuid4

import httpx
from fastapi import APIRouter, HTTPException, Path, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..engines.audio_intake import validate_audio_upload
from ..engines.call_transcript_engine import analyze_call_transcript
from ..engines.evidence import text
from ..history import History, HistoryUnavailable
from ..intelligence.urlhaus import (
    REFRESH_BUDGET_SECONDS,
    FeedState,
    UrlhausFeed,
    download_urlhaus_feed,
    load_urlhaus_feed_bytes,
)
from ..ml.models import MODEL_NAMES, Models
from ..orchestrator import active_feed, history_owner, run_scan, service
from .errors import api_error
from .schemas import (
    MAX_TRANSCRIPT_LENGTH,
    AudioIntakeReport,
    AudioValidationResult,
    CallTranscriptReport,
    CallTranscriptRequest,
    Capabilities,
    Check,
    EmailScanReport,
    EmailScanRequest,
    ErrorResponse,
    FeedbackRequest,
    IntelligenceSummary,
    MessageScanReport,
    MessageScanRequest,
    QrScanReport,
    QrScanRequest,
    SavedScanItem,
    ScanReport,
    TranscriptionStatus,
    UrlScanReport,
    UrlScanRequest,
)

router = APIRouter(prefix="/api/v1")
ANALYSIS_ERRORS = {
    401: {"model": ErrorResponse, "description": "A valid private history key is required when saving reports"},
    413: {"model": ErrorResponse, "description": "Request body too large"},
    422: {"model": ErrorResponse, "description": "Invalid request or scanner input"},
    429: {"model": ErrorResponse, "description": "Request limit reached"},
}
ScanId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", max_length=32)]
logger = logging.getLogger("uvicorn.error").getChild("trustlens")


def current_feed(request: Request) -> UrlhausFeed | None:
    store: FeedState | None = service(request, "urlhaus", None)
    return store.feed if store else None


def require_cron(request: Request) -> None:
    secret = getenv("CRON_SECRET")
    if not secret or not compare_digest(request.headers.get("authorization", "").encode(), f"Bearer {secret}".encode()):
        raise HTTPException(status_code=404)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/capabilities")
async def capabilities(request: Request) -> Capabilities:
    models = service(request, "models", Models())
    return Capabilities(
        scanners=["url", "message", "call-transcript", "email", "qr"],
        providers=["urlhaus"] if current_feed(request) is not None else [],
        models=[MODEL_NAMES[kind] for kind in models.classifiers],
        history=service(request, "history", None) is not None,
        explanations=service(request, "explanations", None) is not None,
        audio_transcription="not_available",
    )


@router.get("/intel/summary", include_in_schema=False)
@router.get("/intelligence/summary")
async def intelligence_summary(request: Request) -> IntelligenceSummary:
    feed = await active_feed(request)
    if feed is None:
        return IntelligenceSummary(status="not_configured")
    current = feed.is_current(datetime.now(UTC))
    return IntelligenceSummary(
        status="current" if current else "unavailable", feed_updated_at=feed.updated_at,
        listed_urls=feed.count if current else None,
    )


@router.post("/analyze/url", response_model=UrlScanReport, responses=ANALYSIS_ERRORS)
async def scan_url(payload: UrlScanRequest, request: Request) -> ScanReport:
    """Check a web address for warning signs without visiting the destination."""
    return await run_scan(request, payload)


@router.post("/analyze/message", response_model=MessageScanReport, responses=ANALYSIS_ERRORS)
async def scan_message(payload: MessageScanRequest, request: Request) -> ScanReport:
    """Check pasted SMS or chat text and embedded web addresses for warning signs."""
    return await run_scan(request, payload)


@router.post("/analyze/call-transcript", response_model=CallTranscriptReport, responses=ANALYSIS_ERRORS)
async def scan_call_transcript(payload: CallTranscriptRequest, request: Request) -> ScanReport:
    """Review a written call transcript for warning signs without verifying caller identity."""
    return await run_scan(request, payload)


@router.post("/audio/intake", response_model=AudioIntakeReport, responses=ANALYSIS_ERRORS)
async def intake_audio(request: Request) -> AudioIntakeReport:
    """Validate an audio container with explicit consent; transcription is not available."""
    content_type = request.headers.get("content-type", "").lower()
    if not content_type.startswith("multipart/form-data"):
        raise api_error(422, "invalid_request")
    try:
        form = await request.form(max_files=1, max_fields=3, max_part_size=MAX_TRANSCRIPT_LENGTH + 1024)
    except StarletteHTTPException as exc:
        if exc.status_code == 413:
            raise
        raise api_error(422, "invalid_request") from None
    try:
        if len(form) > 3 or any(key not in {"audio", "consent", "transcript"} for key in form):
            raise api_error(422, "invalid_request")
        if form.getlist("consent") != ["true"]:
            raise api_error(422, "consent_required")
        uploads = form.getlist("audio")
        if len(uploads) != 1 or not isinstance(uploads[0], UploadFile):
            raise api_error(422, "audio_required")
        validation = await validate_audio_upload(uploads[0])

        supplied = form.get("transcript")
        transcript_report: CallTranscriptReport | None = None
        if supplied is not None:
            if not isinstance(supplied, str):
                raise api_error(422, "invalid_request")
            if not supplied.strip():
                raise api_error(422, "transcript_required")
            if len(supplied) > MAX_TRANSCRIPT_LENGTH:
                raise api_error(422, "transcript_too_long")
            feed = await active_feed(request)
            transcript_report = await run_in_threadpool(analyze_call_transcript, supplied, feed)
    finally:
        await form.close()

    report = AudioIntakeReport(
        scan_id=uuid4().hex,
        created_at=datetime.now(UTC),
        validation=AudioValidationResult(
            format=validation.format, size_bytes=validation.size_bytes, consent=True,
        ),
        transcription=TranscriptionStatus(detail=text(
            "Local speech-to-text is not available in this milestone. No transcript was generated from the audio file.",
            "इस चरण में स्थानीय ऑडियो-से-टेक्स्ट सुविधा उपलब्ध नहीं है। ऑडियो फ़ाइल से कोई टेक्स्ट नहीं बनाया गया।",
        )),
        checks=[
            Check(
                name="audio_validation",
                title=text("Audio file validation", "ऑडियो फ़ाइल की जाँच"),
                status="completed",
                detail=text(
                    "Checked the file size, container signature, and extension/MIME agreement without decoding, storing, or transcribing the audio.",
                    "ऑडियो को डिकोड, सहेजे या टेक्स्ट में बदले बिना फ़ाइल का आकार, कंटेनर हस्ताक्षर और एक्सटेंशन/MIME मेल जाँचा गया।",
                ),
            ),
            Check(
                name="local_transcription",
                title=text("Local speech-to-text", "स्थानीय ऑडियो-से-टेक्स्ट"),
                status="not_available",
                detail=text(
                    "No speech-to-text model is bundled or enabled. A separate explicit consent and local model download are required before transcription can be offered.",
                    "कोई ऑडियो-से-टेक्स्ट मॉडल शामिल या सक्रिय नहीं है। ट्रांसक्रिप्शन से पहले अलग स्पष्ट अनुमति और स्थानीय मॉडल डाउनलोड आवश्यक होगा।",
                ),
            ),
        ],
        limitations=[
            text(
                "The audio was not decoded or listened to. A recognised container signature does not confirm playable audio, speech content, speaker identity, or voice authenticity.",
                "ऑडियो डिकोड या सुना नहीं गया। मान्य कंटेनर हस्ताक्षर से यह साबित नहीं होता कि ऑडियो चल सकता है, उसमें बोली है, या किसने बोली।",
            ),
            text(
                "No threat assessment is produced from the audio file. Any assessment shown below applies only to transcript text you supplied yourself.",
                "ऑडियो फ़ाइल से कोई खतरे का आकलन नहीं किया जाता। नीचे दिखाया गया आकलन केवल आपके द्वारा खुद दिए गए टेक्स्ट पर लागू होता है।",
            ),
            text(
                "File bytes are sent to this API for in-memory signature validation; the web server may briefly spool large uploads to temporary storage before discarding them. No audio is saved, logged, or sent to external services.",
                "हस्ताक्षर जाँच के लिए फ़ाइल के बाइट्स इस API को भेजे जाते हैं; बड़ी फ़ाइलें सर्वर पर थोड़े समय के लिए अस्थायी संग्रहण में हो सकती हैं, फिर हटा दी जाती हैं। ऑडियो सहेजा, लॉग या बाहरी सेवा को भेजा नहीं जाता।",
            ),
        ],
        recommendations=[
            text(
                "Type or paste what was said into the call transcript scanner to check the wording for warning signs.",
                "बातचीत में कही गई बातें कॉल ट्रांसक्रिप्ट जाँच में पेस्ट करें, ताकि शब्दों में चेतावनी के संकेत जाँचे जा सकें।",
            ),
            text(
                "Verify unexpected calls through the organisation's official number or app before sharing codes or money.",
                "कोड या पैसे साझा करने से पहले अप्रत्याशित कॉल की पुष्टि संस्था के आधिकारिक नंबर या ऐप से करें।",
            ),
        ],
        transcript_analysis=transcript_report,
    )
    logger.info(json.dumps({
        "event": "audio_intake", "request_id": getattr(request.state, "request_id", None),
        "format": report.validation.format, "size_bytes": report.validation.size_bytes,
        "transcript_supplied": transcript_report is not None,
    }))
    return report


@router.post("/analyze/email", response_model=EmailScanReport, responses=ANALYSIS_ERRORS)
async def scan_email(payload: EmailScanRequest, request: Request) -> ScanReport:
    """Review pasted email body text or RFC 5322 email source."""
    return await run_scan(request, payload)


@router.post("/analyze/qr", response_model=QrScanReport, responses=ANALYSIS_ERRORS)
async def scan_qr(payload: QrScanRequest, request: Request) -> ScanReport:
    """Review decoded QR text without opening its destination."""
    return await run_scan(request, payload)


def private_history(request: Request) -> tuple[History, str]:
    owner = history_owner(request)
    history = service(request, "history", None)
    if history is None:
        raise api_error(503, "history_unavailable")
    return history, owner


@router.get("/scans")
async def saved_scans(request: Request) -> list[SavedScanItem]:
    history, owner = private_history(request)
    return await history.list(owner)


@router.get("/scans/{scan_id}")
async def saved_report(scan_id: ScanId, request: Request) -> ScanReport:
    history, owner = private_history(request)
    report = await history.get(owner, scan_id)
    if report is None:
        raise api_error(404, "report_not_found")
    return report


@router.delete("/scans/{scan_id}", status_code=204)
async def delete_report(scan_id: ScanId, request: Request) -> Response:
    history, owner = private_history(request)
    await history.delete(owner, scan_id)
    return Response(status_code=204)


@router.delete("/scans", status_code=204)
async def delete_reports(request: Request) -> Response:
    history, owner = private_history(request)
    await history.delete(owner)
    return Response(status_code=204)


@router.post("/feedback", status_code=204)
async def submit_feedback(payload: FeedbackRequest, request: Request) -> Response:
    history, owner = private_history(request)
    if not await history.feedback(owner, payload):
        raise api_error(404, "report_not_found")
    return Response(status_code=204)


@router.get("/maintenance/purge", status_code=204, include_in_schema=False)
async def purge_expired(request: Request) -> Response:
    require_cron(request)
    history = service(request, "history", None)
    if history is not None:
        await history.purge_expired()
    return Response(status_code=204)


@router.get("/maintenance/refresh-urlhaus", status_code=204, include_in_schema=False)
async def refresh_urlhaus(request: Request) -> Response:
    require_cron(request)
    key = getenv("URLHAUS_AUTH_KEY")
    store: FeedState | None = service(request, "urlhaus", None)
    history: History | None = service(request, "history", None)
    if not key or store is None or history is None:
        raise HTTPException(status_code=503)
    try:
        async with asyncio.timeout(REFRESH_BUDGET_SECONDS):
            feed = load_urlhaus_feed_bytes(await download_urlhaus_feed(key))
            if feed.updated_at is None:
                raise ValueError("URLhaus CSV has no timestamp")
            await history.save_feed(feed.updated_at, feed.digests, feed.count)
    except (httpx.HTTPError, HistoryUnavailable, TimeoutError, ValueError) as exc:
        logger.warning(json.dumps({
            "event": "urlhaus_refresh_failed", "error_type": type(exc).__name__,
            "provider_status": getattr(getattr(exc, "response", None), "status_code", None),
            # FeedError is built without the request URL or Auth-Key; other errors can echo them.
            "detail": str(exc)[:200] if isinstance(exc, ValueError) else None,
        }))
        raise HTTPException(status_code=503) from None
    store.feed = feed
    logger.info(json.dumps({"event": "urlhaus_refresh", "listed_urls": feed.count}))
    return Response(status_code=204)
