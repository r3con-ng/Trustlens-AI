import re
from email import policy
from email.errors import MessageError
from email.message import EmailMessage
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import PurePosixPath

from ..api.schemas import MAX_EMAIL_LENGTH, Check, EmailScanReport
from ..intelligence.urlhaus import UrlhausFeed
from .evidence import signal, text
from .message_engine import analyze_message
from .url_parser import InvalidUrl, parse_url

AUTH_FAILURE = re.compile(r"(?:^|[;\s])(?:spf|dkim|dmarc)=(?:fail|softfail|permerror)\b", re.IGNORECASE)
DISPLAY_ADDRESS = re.compile(r"[\w.+-]+@([\w.-]+\.[^\W\d_]{2,})")
ACTIVE_EXTENSIONS = {".exe", ".msi", ".bat", ".cmd", ".js", ".vbs", ".ps1", ".scr", ".lnk", ".apk", ".docm", ".xlsm"}


class InvalidEmail(ValueError):
    pass


class EmailText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.links: list[str] = []
        self.hidden: str | None = None

    def handle_starttag(self, tag, attrs) -> None:
        if tag in {"style", "script"}:
            self.hidden = tag
        if tag == "a" and self.hidden is None and len(self.links) < 40:
            self.links.extend(value for key, value in attrs if key == "href" and value and value.lower().startswith(("http://", "https://", "//")))

    def handle_endtag(self, tag) -> None:
        if self.hidden == tag:
            self.hidden = None

    def handle_data(self, data) -> None:
        if self.hidden is None:
            self.parts.append(data)


def normalize_domain(domain: str) -> str | None:
    if not domain or any(char in domain for char in "/:@?#[]"):
        return None
    try:
        return parse_url(f"https://{domain}").hostname
    except InvalidUrl:
        return None


def sender_identity(message: EmailMessage, field: str) -> tuple[str | None, str]:
    headers = message.get_all(field, [])
    if len(headers) != 1 or headers[0].defects or len(headers[0].addresses) != 1:
        return None, ""
    address = headers[0].addresses[0]
    return normalize_domain(address.domain), address.display_name


def read_parts(message: EmailMessage) -> tuple[list[str], int, bool]:
    snippets = [str(message["Subject"] or "")]
    attachments = 0
    active_attachment = False
    remaining = [message]
    while remaining:
        part = remaining.pop()
        filename = part.get_filename()
        if filename or part.get_content_disposition() == "attachment" or part.get_content_maintype() == "message":
            attachments += 1
            active_attachment |= PurePosixPath(filename or "").suffix.casefold() in ACTIVE_EXTENSIONS
        elif part.is_multipart():
            remaining.extend(reversed(list(part.iter_parts())))
        elif part.get_content_type() in {"text/plain", "text/html"}:
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            try:
                decoded = payload.decode(charset, errors="replace")
            except (LookupError, UnicodeError):
                decoded = payload.decode("utf-8", errors="replace")
            if part.get_content_type() == "text/html":
                parser = EmailText()
                parser.feed(decoded)
                parser.close()
                snippets.extend(parser.links)
                snippets.append(" ".join(parser.parts))
            else:
                snippets.append(decoded)
    return snippets, attachments, active_attachment


def analyze_email(source: str, feed: UrlhausFeed | None) -> EmailScanReport:
    try:
        email = BytesParser(policy=policy.default).parsebytes(source.encode("utf-8"))
        sender, display_name = sender_identity(email, "From")
        reply_to, _ = sender_identity(email, "Reply-To")
        snippets, attachments, active_attachment = read_parts(email)
        failed_auth = any(AUTH_FAILURE.search(value) for value in email.get_all("Authentication-Results", []))
    except (MessageError, RecursionError, ValueError, IndexError) as exc:
        raise InvalidEmail from exc

    result = analyze_message("\n".join(snippets)[:MAX_EMAIL_LENGTH], feed)
    displayed = {normalize_domain(domain) for domain in DISPLAY_ADDRESS.findall(display_name)} - {None}
    if sender and displayed - {sender}:
        result.indicators.append(signal(
            "display_address_mismatch", text("Display name contains a different email domain", "दिख रहे नाम में ईमेल डोमेन अलग है"),
            text("The address shown in the display name differs from the supplied From address. Verify the sender independently.",
                 "दिख रहे नाम में दिया पता From पते से अलग है। भेजने वाले की खुद पुष्टि करें।"),
        ))
    if sender and reply_to and sender != reply_to:
        result.indicators.append(signal(
            "reply_to_mismatch", text("Reply-To uses a different domain", "जवाब भेजने का डोमेन अलग है"),
            text("A reply may go to a different organisation. Mailing lists can use this pattern too.",
                 "जवाब किसी दूसरी संस्था को जा सकता है। मेलिंग लिस्ट में भी ऐसा हो सकता है।"),
        ))
    if failed_auth:
        result.indicators.append(signal(
            "mail_auth_failure", text("Mail header reports an authentication failure", "हेडर में प्रमाणीकरण विफल बताया गया है"),
            text("A pasted header reports an SPF, DKIM or DMARC failure. The header itself has not been verified.",
                 "दिए गए हेडर में SPF, DKIM या DMARC विफल बताया गया है। हेडर की खुद पुष्टि नहीं हुई है।"),
        ))
    if active_attachment:
        result.indicators.append(signal(
            "active_attachment", text("Attachment type needs review", "अटैचमेंट के प्रकार की जाँच करें"),
            text("An attachment name has an extension that can run software or macros.",
                 "एक अटैचमेंट का एक्सटेंशन सॉफ़्टवेयर या मैक्रो चला सकता है।"), severity="medium",
        ))
    if result.assessment == "suspicious" or active_attachment:
        result.assessment = "suspicious"
        result.summary = text("The email contains a request, link or attachment type worth verifying before you act.",
                              "ईमेल के अनुरोध, लिंक या अटैचमेंट पर कोई कदम उठाने से पहले उसकी पुष्टि करें।")
    elif result.indicators:
        result.summary = text("Some email signals need more context. Verify the sender independently.",
                              "ईमेल के कुछ संकेत समझने के लिए और संदर्भ चाहिए। भेजने वाले की खुद पुष्टि करें।")
    result.checks.insert(0, Check(
        name="email_headers", title=text("Email headers and attachments", "ईमेल हेडर और अटैचमेंट"), status="completed",
        detail=text(f"Read the supplied header fields and counted {attachments} attachment(s).",
                    f"दिए गए हेडर पढ़े और {attachments} अटैचमेंट गिने।"),
    ))
    result.limitations.append(text(
        "Pasted headers can be forged. TrustLens neither verifies mail authentication nor opens or inspects attachment contents.",
        "दिए गए हेडर नकली हो सकते हैं। TrustLens ईमेल प्रमाणीकरण की पुष्टि नहीं करता, न अटैचमेंट खोलता या उसकी सामग्री जाँचता है।",
    ))
    return EmailScanReport.model_validate(result.model_dump() | {
        "scan_type": "email", "sender_domain": sender, "attachment_count": attachments,
    })
