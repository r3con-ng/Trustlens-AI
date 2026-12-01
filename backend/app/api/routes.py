from datetime import UTC, datetime
from hmac import compare_digest
from os import getenv
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request, Response

from ..history import History
from ..intelligence.urlhaus import UrlhausFeed
from ..ml.models import MODEL_NAMES, Models
from ..orchestrator import history_owner, run_scan, service
from .errors import api_error
from .schemas import (
    CallTranscriptReport, CallTranscriptRequest, Capabilities, EmailScanReport, EmailScanRequest,
    ErrorResponse, FeedbackRequest, IntelligenceSummary, MessageScanReport, MessageScanRequest,
    QrScanReport, QrScanRequest, SavedScanItem, ScanReport, UrlScanReport, UrlScanRequest,
)

router = APIRouter(prefix="/api/v1")
ANALYSIS_ERRORS = {
    401: {"model": ErrorResponse, "description": "A valid private history key is required when saving reports"},
    413: {"model": ErrorResponse, "description": "Request body too large"},
    422: {"model": ErrorResponse, "description": "Invalid request or scanner input"},
    429: {"model": ErrorResponse, "description": "Request limit reached"},
}
ScanId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", max_length=32)]


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/capabilities")
async def capabilities(request: Request) -> Capabilities:
    models = service(request, "models", Models())
    return Capabilities(
        scanners=["url", "message", "call-transcript", "email", "qr"],
        providers=["urlhaus"] if service(request, "urlhaus_feed", None) is not None else [],
        models=[MODEL_NAMES[kind] for kind in models.classifiers],
        history=service(request, "history", None) is not None,
        explanations=service(request, "explanations", None) is not None,
    )


@router.get("/intel/summary", include_in_schema=False)
@router.get("/intelligence/summary")
async def intelligence_summary(request: Request) -> IntelligenceSummary:
    feed: UrlhausFeed | None = service(request, "urlhaus_feed", None)
    if feed is None:
        return IntelligenceSummary(status="not_configured")
    current = feed.is_current(datetime.now(UTC))
    return IntelligenceSummary(
        status="current" if current else "unavailable", feed_updated_at=feed.updated_at,
        listed_urls=len(feed.urls) if current else None,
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
    secret = getenv("CRON_SECRET")
    if not secret or not compare_digest(request.headers.get("authorization", "").encode(), f"Bearer {secret}".encode()):
        raise HTTPException(status_code=404)
    history = service(request, "history", None)
    if history is not None:
        await history.purge_expired()
    return Response(status_code=204)
