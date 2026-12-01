import json
import logging
from time import perf_counter
from typing import TypeVar

from fastapi import Request
from starlette.concurrency import run_in_threadpool

from .api.errors import api_error, rate_limit_error
from .api.schemas import (
    CallTranscriptRequest, EmailScanRequest, MessageScanRequest, QrScanRequest, ScanReport, TextScanReport, UrlScanRequest,
)
from .engines.call_transcript_engine import analyze_call_transcript
from .engines.email_engine import InvalidEmail, analyze_email
from .engines.message_engine import analyze_message
from .engines.qr_engine import analyze_qr
from .engines.url_engine import analyze_parsed_url
from .engines.url_parser import InvalidUrl, parse_url
from .explanations import OpenRouter, explain_report, explanation_unavailable
from .history import History, HistoryUnavailable, owner_digest
from .intelligence.urlhaus import FeedState, UrlhausFeed
from .limits import RequestLimits
from .ml.evidence import assess_model
from .ml.models import Models

ScanInput = UrlScanRequest | MessageScanRequest | CallTranscriptRequest | EmailScanRequest | QrScanRequest
Service = TypeVar("Service")
logger = logging.getLogger("uvicorn.error").getChild("trustlens")


def service(request: Request, name: str, default: Service) -> Service:
    return getattr(request.state, name, default)


def history_owner(request: Request) -> str:
    owner = owner_digest(request.headers.get("authorization"))
    if owner is None:
        raise api_error(401, "history_unauthorized")
    limiter: RequestLimits | None = service(request, "limits", None)
    retry = limiter.history_retry_after(owner) if limiter else None
    if retry is not None:
        raise rate_limit_error(retry)
    return owner


def detect(payload: ScanInput, feed: UrlhausFeed | None, models: Models) -> tuple[ScanReport, dict | None]:
    parsed = None
    try:
        match payload:
            case UrlScanRequest(url=value):
                parsed = parse_url(value)
                report = analyze_parsed_url(parsed, feed)
            case MessageScanRequest(text=value):
                if not value.strip():
                    raise api_error(422, "message_required")
                report = analyze_message(value, feed)
            case CallTranscriptRequest(transcript=value):
                if not value.strip():
                    raise api_error(422, "transcript_required")
                report = analyze_call_transcript(value, feed)
            case EmailScanRequest(email=value):
                if not value.strip():
                    raise api_error(422, "email_required")
                report = analyze_email(value, feed)
            case QrScanRequest(payload=value):
                if not value.strip():
                    raise api_error(422, "qr_required")
                report, parsed = analyze_qr(value, feed)
    except InvalidUrl:
        raise api_error(422, "invalid_url") from None
    except InvalidEmail:
        raise api_error(422, "invalid_email") from None

    model_run = None
    if parsed is not None:
        model_run = assess_model(report, models, "url", parsed)
    elif isinstance(payload, MessageScanRequest):
        model_run = assess_model(report, models, "message", payload.text)
    return report, model_run


async def run_scan(request: Request, payload: ScanInput) -> ScanReport:
    owner = history_owner(request) if payload.save_report else None
    started = perf_counter()
    store: FeedState | None = service(request, "urlhaus", None)
    feed: UrlhausFeed | None = store.feed if store else None
    models: Models = service(request, "models", Models())
    report, model_run = await run_in_threadpool(detect, payload, feed, models)
    if payload.explain:
        provider: OpenRouter | None = service(request, "explanations", None)
        limiter: RequestLimits | None = service(request, "limits", None)
        if provider is None:
            report.checks.append(explanation_unavailable())
        else:
            await explain_report(report, provider, limiter=limiter, scope=request.scope)
    if owner is not None:
        history: History | None = service(request, "history", None)
        report.history_status = "unavailable"
        if history is not None:
            try:
                await history.save(owner, report)
                report.history_status = "saved"
            except HistoryUnavailable:
                pass

    checks = {check.name: check.status for check in report.checks}
    logger.info(json.dumps({
        "event": "analysis", "request_id": getattr(request.state, "request_id", None),
        "scanner": report.scan_type, "assessment": report.assessment, "latency_ms": round((perf_counter() - started) * 1000, 2),
        "language": report.language.primary if isinstance(report, TextScanReport) else None,
        "reputation": report.intelligence.status, "model": model_run,
        "explanation": checks.get("evidence_explanation"), "history": report.history_status,
    }))
    return report
