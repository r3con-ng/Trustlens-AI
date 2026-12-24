from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

MAX_URL_LENGTH = 2048
MAX_MESSAGE_LENGTH = 5000
MAX_TRANSCRIPT_LENGTH = 10_000
MAX_EMAIL_LENGTH = 48_000
MAX_QR_LENGTH = 4096
MAX_AUDIO_BYTES = 4 * 1024 * 1024
SchemaVersion = Literal["1.0"]
ScanType = Literal["url", "message", "call_transcript", "email", "qr"]
AudioFormat = Literal["wav", "mp3", "ogg", "flac", "m4a", "webm"]
Assessment = Literal["suspicious", "inconclusive"]
UrlIndicatorName = Literal[
    "embedded_userinfo",
    "unencrypted_connection",
    "ip_address_host",
    "many_hostname_labels",
    "long_url",
    "internationalized_domain",
    "sensitive_action_words",
    "shortened_link",
    "unusual_port",
]
MessageIndicatorName = Literal["urgency", "account_threat", "credential_request", "payment_request", "recruitment_fee"]
CallIndicatorName = Literal[
    "authority_claim", "arrest_threat", "secrecy_pressure", "remote_access_request", "safe_account_transfer",
]
IndicatorName = UrlIndicatorName | MessageIndicatorName | CallIndicatorName | Literal[
    "urlhaus_match", "model_signal", "reply_to_mismatch", "display_address_mismatch", "mail_auth_failure",
    "active_attachment", "payment_qr",
]
IndicatorSource = Literal["rule_engine", "urlhaus", "trustlens_model"]
Severity = Literal["low", "medium"]
ErrorCode = Literal[
    "invalid_request", "invalid_url", "url_too_long", "message_required", "message_too_long",
    "transcript_required", "transcript_too_long", "email_required", "email_too_long", "invalid_email",
    "qr_required", "qr_too_long", "consent_required", "audio_required", "audio_empty",
    "audio_too_large", "audio_unsupported", "request_too_large", "rate_limited", "history_unavailable",
    "history_unauthorized", "report_not_found", "service_unavailable",
]


class ScanOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    save_report: Annotated[bool, Field(strict=True)] = False
    explain: Annotated[bool, Field(strict=True)] = False


class UrlScanRequest(ScanOptions):
    url: Annotated[str, StringConstraints(strict=True, max_length=MAX_URL_LENGTH)]


class MessageScanRequest(ScanOptions):
    text: Annotated[str, StringConstraints(strict=True, max_length=MAX_MESSAGE_LENGTH)]


class CallTranscriptRequest(ScanOptions):
    transcript: Annotated[str, StringConstraints(strict=True, max_length=MAX_TRANSCRIPT_LENGTH)]


class EmailScanRequest(ScanOptions):
    email: Annotated[str, StringConstraints(strict=True, max_length=MAX_EMAIL_LENGTH)]


class QrScanRequest(ScanOptions):
    payload: Annotated[str, StringConstraints(strict=True, max_length=MAX_QR_LENGTH)]


class LocalizedText(BaseModel):
    en: str
    hi: str


class UrlTarget(BaseModel):
    hostname: str
    port: int | None


class Indicator(BaseModel):
    id: str
    name: IndicatorName
    title: LocalizedText
    source: IndicatorSource = "rule_engine"
    severity: Severity
    evidence: LocalizedText
    evidence_span: None = None


class Check(BaseModel):
    name: Literal[
        "link_structure", "message_patterns", "call_transcript_patterns", "embedded_url_structure",
        "reputation", "model_inference", "email_headers", "qr_payload", "evidence_explanation",
        "audio_validation", "local_transcription",
    ]
    title: LocalizedText
    status: Literal["completed", "partial", "not_applicable", "not_configured", "not_available"]
    detail: LocalizedText


class ModelRun(BaseModel):
    name: str
    version: str
    status: Literal["completed", "failed", "not_available"]


class Intelligence(BaseModel):
    status: Literal["not_configured"] = "not_configured"
    sources: list[str] = Field(default_factory=list)


class UrlhausIntelligence(BaseModel):
    status: Literal["match", "no_match", "unavailable"]
    sources: list[Literal["urlhaus"]] = Field(default_factory=lambda: ["urlhaus"])
    feed_updated_at: datetime | None


class ScanReport(BaseModel):
    schema_version: SchemaVersion = "1.0"
    scan_id: str
    scan_type: ScanType
    created_at: datetime
    assessment: Assessment
    risk_score: Annotated[int, Field(ge=0, le=100)] | None = None
    confidence: Annotated[float, Field(ge=0, le=1)] | None = None
    summary: LocalizedText
    threat_categories: list[str] = Field(default_factory=list)
    indicators: list[Indicator]
    checks: list[Check]
    models: list[ModelRun] = Field(default_factory=list)
    intelligence: Intelligence | UrlhausIntelligence = Field(default_factory=Intelligence)
    recommendations: list[LocalizedText]
    limitations: list[LocalizedText]
    history_status: Literal["saved", "unavailable"] | None = None


class UrlScanReport(ScanReport):
    scan_type: Literal["url"] = "url"
    target: UrlTarget
    language: None = None


class MessageLanguage(BaseModel):
    primary: Literal["en", "hi", "hinglish", "mixed", "unknown"]
    code_mixed: bool


class EmbeddedUrl(BaseModel):
    target: UrlTarget
    assessment: Assessment
    indicators: list[Indicator]


class TextScanReport(ScanReport):
    language: MessageLanguage
    embedded_urls: list[EmbeddedUrl]


class MessageScanReport(TextScanReport):
    scan_type: Literal["message"] = "message"


class CallTranscriptReport(TextScanReport):
    scan_type: Literal["call_transcript"] = "call_transcript"


class EmailScanReport(TextScanReport):
    scan_type: Literal["email"] = "email"
    sender_domain: str | None
    attachment_count: int


class QrScanReport(ScanReport):
    scan_type: Literal["qr"] = "qr"
    payload_type: Literal["url", "payment", "other", "invalid_url"]
    target: UrlTarget | None = None


class AudioValidationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format: AudioFormat
    size_bytes: Annotated[int, Field(ge=0, le=MAX_AUDIO_BYTES)]
    consent: Literal[True]


class TranscriptionStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["not_available"] = "not_available"
    detail: LocalizedText


class AudioIntakeReport(BaseModel):
    """Result of bounded audio intake; deliberately has no audio-derived assessment."""

    schema_version: SchemaVersion = "1.0"
    scan_id: str
    scan_type: Literal["audio"] = "audio"
    created_at: datetime
    validation: AudioValidationResult
    transcription: TranscriptionStatus
    checks: list[Check]
    limitations: list[LocalizedText]
    recommendations: list[LocalizedText]
    transcript_analysis: CallTranscriptReport | None = None


class Capabilities(BaseModel):
    schema_version: SchemaVersion = "1.0"
    scanners: list[Literal["url", "message", "call-transcript", "email", "qr"]]
    providers: list[str]
    models: list[str]
    history: bool = False
    explanations: bool = False
    audio_transcription: Literal["not_available"] = "not_available"


class IntelligenceSummary(BaseModel):
    source: Literal["urlhaus"] = "urlhaus"
    status: Literal["not_configured", "unavailable", "current"]
    feed_updated_at: datetime | None = None
    listed_urls: int | None = None


class SavedScanItem(BaseModel):
    scan_id: str
    scan_type: ScanType
    created_at: datetime
    assessment: Assessment


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scan_id: Annotated[str, Field(pattern=r"^[0-9a-f]{32}$", max_length=32)]
    verdict: Literal["helpful", "too_strong", "missed_warning"]


class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str


class ErrorResponse(BaseModel):
    detail: ErrorDetail
