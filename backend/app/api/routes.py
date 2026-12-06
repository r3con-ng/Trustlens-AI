import asyncio
import json
import logging
from datetime import UTC, datetime
from hmac import compare_digest
from os import getenv
from typing import Annotated

import httpx
from fastapi import APIRouter, HTTPException, Path, Request, Response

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
    CallTranscriptReport,
    CallTranscriptRequest,
    Capabilities,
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
