from fastapi import HTTPException

from .schemas import (
    MAX_AUDIO_BYTES,
    MAX_EMAIL_LENGTH,
    MAX_MESSAGE_LENGTH,
    MAX_QR_LENGTH,
    MAX_TRANSCRIPT_LENGTH,
    MAX_URL_LENGTH,
    ErrorCode,
    ErrorDetail,
    ErrorResponse,
)

MESSAGES: dict[ErrorCode, str] = {
    "invalid_request": "Send the scanner's input as text in a JSON object.",
    "invalid_url": "Enter a valid HTTP or HTTPS address, such as example.com.",
    "url_too_long": f"Enter a link of {MAX_URL_LENGTH:,} characters or fewer.",
    "message_required": "Enter a message to check.",
    "message_too_long": f"Enter a message of {MAX_MESSAGE_LENGTH:,} characters or fewer.",
    "transcript_required": "Enter a written call transcript to check.",
    "transcript_too_long": f"Enter a transcript of {MAX_TRANSCRIPT_LENGTH:,} characters or fewer.",
    "email_required": "Enter a message or .eml source to check.",
    "email_too_long": f"Enter an email of {MAX_EMAIL_LENGTH:,} characters or fewer.",
    "invalid_email": "The scanner could not read this email source.",
    "qr_required": "Decode a QR image or enter its text.",
    "qr_too_long": f"Enter a QR payload of {MAX_QR_LENGTH:,} characters or fewer.",
    "consent_required": "Explicit consent is required before validating an audio file.",
    "audio_required": "Choose an audio file to validate.",
    "audio_empty": "The audio file is empty or too short to check.",
    "audio_too_large": f"Choose an audio file of {MAX_AUDIO_BYTES // (1024 * 1024)} MiB or smaller.",
    "audio_unsupported": "This file is not a recognised WAV, MP3, OGG, FLAC, M4A, or WebM audio container.",
    "request_too_large": "The request body is too large.",
    "rate_limited": "Too many requests. Wait a moment and try again.",
    "history_unavailable": "Saved reports are temporarily unavailable.",
    "history_unauthorized": "A valid private history key is required.",
    "report_not_found": "This report was not found or has expired.",
    "service_unavailable": "The service could not complete this request. Try again in a moment.",
}


def error_body(code: ErrorCode) -> dict:
    return ErrorResponse(detail=ErrorDetail(code=code, message=MESSAGES[code])).model_dump()


def api_error(status_code: int, code: ErrorCode) -> HTTPException:
    return HTTPException(status_code=status_code, detail=error_body(code)["detail"])


def rate_limit_error(retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=429, detail=error_body("rate_limited")["detail"], headers={"Retry-After": str(retry_after)},
    )
