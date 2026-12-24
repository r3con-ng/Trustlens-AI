import json
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import Error
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .api.errors import api_error, error_body
from .api.routes import router
from .api.schemas import MAX_AUDIO_BYTES, ErrorCode
from .explanations import OpenRouter
from .history import History, HistoryUnavailable
from .intelligence.urlhaus import FeedState, feed_from_snapshot, load_urlhaus_feed
from .limits import RequestLimits
from .ml.models import load_models

MAX_BODY_BYTES = 32 * 1024
BODY_LIMITS = {
    "/api/v1/analyze/message": 64 * 1024,
    "/api/v1/analyze/call-transcript": 128 * 1024,
    "/api/v1/analyze/email": 576 * 1024,
    "/api/v1/analyze/qr": 52 * 1024,
    # Multipart overhead stays below Vercel's 4.5 MB serverless request-body cap.
    "/api/v1/audio/intake": MAX_AUDIO_BYTES + 64 * 1024,
}
LENGTH_ERRORS: dict[tuple[str, str], ErrorCode] = {
    ("body", "url"): "url_too_long",
    ("body", "text"): "message_too_long",
    ("body", "transcript"): "transcript_too_long",
    ("body", "email"): "email_too_long",
    ("body", "payload"): "qr_too_long",
}
logger = logging.getLogger("uvicorn.error").getChild("trustlens")


class ApiRequestMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/v1/"):
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        started = perf_counter()
        state = scope.setdefault("state", {})
        state["request_id"] = request_id
        remaining_bytes = BODY_LIMITS.get(scope["path"], MAX_BODY_BYTES)
        response_started = False

        async def receive_limited() -> Message:
            nonlocal remaining_bytes
            message = await receive()
            if message["type"] == "http.request":
                remaining_bytes -= len(message.get("body", b""))
                if remaining_bytes < 0:
                    raise api_error(413, "request_too_large")
            return message

        async def send_headers(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = "no-store"
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                logger.info(json.dumps({
                    "event": "api_request", "request_id": request_id, "status": message["status"],
                    "latency_ms": round((perf_counter() - started) * 1000, 2),
                }))
            await send(message)

        limiter: RequestLimits | None = state.get("limits")
        retry = limiter.retry_after(scope) if limiter else None
        if retry is not None:
            await JSONResponse(error_body("rate_limited"), status_code=429, headers={"Retry-After": str(retry)})(
                scope, receive, send_headers,
            )
            return
        try:
            await self.app(scope, receive_limited, send_headers)
        except Exception as exc:
            logger.error(json.dumps({"event": "api_failure", "request_id": request_id, "error_type": type(exc).__name__}))
            if response_started:
                raise
            await JSONResponse(error_body("service_unavailable"), status_code=500)(scope, receive, send_headers)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[dict]:
    csv_path = getenv("TRUSTLENS_URLHAUS_CSV")
    feed = None
    models = load_models(getenv("TRUSTLENS_MODELS", "shadow"))
    key, model = getenv("OPENROUTER_API_KEY"), getenv("TRUSTLENS_OPENROUTER_MODEL", "")
    configured = [name.strip() for name in model.split(",")]
    # Enforce free-tier model IDs only; never send a request to a paid model.
    valid = bool(configured) and len(configured) <= 4 and all(
        name.endswith(":free") and re.fullmatch(r"[a-zA-Z0-9_.:/-]{1,128}", name)
        for name in configured
    )
    provider = OpenRouter(",".join(configured), key) if key and valid else None
    if key and model and not valid:
        logger.warning("OpenRouter evidence ordering disabled: every model ID must be an explicit :free model.")
    vercel = getenv("VERCEL") == "1" and getenv("VERCEL_ENV") != "development"
    dsn = getenv("TRUSTLENS_DATABASE_URL")
    history = None
    if dsn and vercel and not getenv("CRON_SECRET"):
        logger.warning("Hosted history requires CRON_SECRET for retention; saved reports are disabled.")
    elif dsn:
        try:
            history = History(dsn, require_tls=vercel)
            await history.pool.open()
        except (Error, ValueError):
            logger.warning("Database configuration is invalid; saved reports are disabled.")
            history = None
    if history is not None:
        try:
            snapshot = await history.load_feed()
            if snapshot:
                feed = feed_from_snapshot(*snapshot)
        except (HistoryUnavailable, ValueError):
            logger.warning("Could not load the saved URLhaus snapshot.")
    if feed is None and csv_path:
        feed = load_urlhaus_feed(Path(csv_path))
    try:
        yield {
            "urlhaus": FeedState(feed), "models": models, "explanations": provider,
            "history": history, "limits": RequestLimits(vercel=vercel),
        }
    finally:
        if history is not None:
            await history.pool.close(timeout=0.4)


app = FastAPI(
    title="TrustLens AI API", version="1.0", lifespan=lifespan,
    docs_url=None if getenv("VERCEL") == "1" else "/docs", redoc_url=None,
)
app.add_middleware(ApiRequestMiddleware)
app.include_router(router)


@app.exception_handler(HistoryUnavailable)
async def unavailable_history(_request: Request, _exc: HistoryUnavailable) -> JSONResponse:
    return JSONResponse(status_code=503, content=error_body("history_unavailable"))


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, exc: RequestValidationError) -> JSONResponse:
    code: ErrorCode = "invalid_request"
    for error in exc.errors():
        field = tuple(error["loc"])
        if error["type"] == "string_too_long" and field in LENGTH_ERRORS:
            code = LENGTH_ERRORS[field]
            break
    return JSONResponse(status_code=422, content=error_body(code))
