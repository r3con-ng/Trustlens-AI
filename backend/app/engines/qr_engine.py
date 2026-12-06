from datetime import UTC, datetime
from uuid import uuid4

from ..api.schemas import MAX_URL_LENGTH, Check, QrScanReport
from ..intelligence.urlhaus import UrlhausFeed
from .evidence import signal, text
from .url_engine import analyze_parsed_url
from .url_parser import InvalidUrl, ParsedUrl, parse_url


def analyze_qr(payload: str, feed: UrlhausFeed | None) -> tuple[QrScanReport, ParsedUrl | None]:
    payload = payload.strip()
    parsed = None
    if len(payload) <= MAX_URL_LENGTH:
        try:
            parsed = parse_url(payload)
        except InvalidUrl:
            pass
    if parsed is not None:
        report = QrScanReport.model_validate(analyze_parsed_url(parsed, feed).model_dump() | {
            "scan_type": "qr", "payload_type": "url",
        })
        report.limitations.append(text(
            "A QR sticker can be replaced. Verify where you got the code before using the address.",
            "QR स्टिकर बदला जा सकता है। पते का इस्तेमाल करने से पहले देखें कि कोड कहाँ से मिला।",
        ))
        return report, parsed

    kind = "other"
    indicators = []
    detail = text("This QR payload is not a supported web address.", "इस QR की सामग्री मान्य वेब पता नहीं है।")
    if payload.lower().startswith("upi:"):
        kind = "payment"
        detail = text("This looks like a UPI payment instruction. The recipient has not been verified.",
                      "यह UPI भुगतान का निर्देश लगता है। पैसे पाने वाले की पुष्टि नहीं हुई है।")
        indicators.append(signal("payment_qr", text("UPI payment QR", "UPI भुगतान का QR"), detail))
    elif payload.lower().startswith(("http:", "https:", "//")):
        kind = "invalid_url"
        detail = text("The QR contains a web address the scanner could not read.", "QR में दिया वेब पता स्कैनर नहीं पढ़ पाया।")
    return QrScanReport(
        scan_id=uuid4().hex, created_at=datetime.now(UTC), payload_type=kind, assessment="inconclusive",
        summary=detail, indicators=indicators,
        checks=[Check(name="qr_payload", title=text("QR payload", "QR की सामग्री"), status="completed", detail=detail)],
        recommendations=[text("Verify the source and any payment recipient independently before acting.",
                              "कोई कदम उठाने से पहले कोड के स्रोत और पैसे पाने वाले की खुद पुष्टि करें।")],
        limitations=[text("The scanner does not open a QR destination or verify payment accounts.",
                           "स्कैनर QR का पता नहीं खोलता और भुगतान खाते की पुष्टि नहीं करता।")],
    ), None
