from datetime import UTC, datetime
from uuid import uuid4

from ..api.schemas import Check, EmbeddedUrl, Indicator, MessageScanReport
from ..intelligence.urlhaus import UrlhausFeed
from .embedded_urls import (
    embedded_link_check,
    embedded_reputation,
    inspect_embedded_links,
)
from .evidence import text
from .message_patterns import estimate_language, message_indicators, normalize_prose


def warrants_review(indicators: list[Indicator], links: list[EmbeddedUrl]) -> bool:
    directed = {indicator.name for indicator in indicators if indicator.severity == "medium"}
    pressure = any(indicator.name in {"urgency", "account_threat"} for indicator in indicators)
    return (
        bool(directed & {"credential_request", "recruitment_fee"})
        or ("payment_request" in directed and pressure)
        or any(link.assessment == "suspicious" for link in links)
    )


def analyze_message(message: str, feed: UrlhausFeed | None = None) -> MessageScanReport:
    links = inspect_embedded_links(message, feed)
    intelligence, reputation = embedded_reputation(links, feed)
    prose = normalize_prose(links.prose)
    indicators = message_indicators(prose)
    suspicious = warrants_review(indicators, links.checked)
    if suspicious:
        summary = text(
            "A request in the message or a web address needs a closer look. Verify it independently before responding.",
            "मैसेज में किसी अनुरोध या वेब पते की दोबारा जाँच करें। जवाब देने से पहले किसी भरोसेमंद ज़रिए से उसकी पुष्टि करें।",
        )
    elif indicators or any(link.indicators for link in links.checked):
        summary = text(
            "Some signals need context. They can also appear in legitimate messages.",
            "कुछ संकेतों को समझने के लिए संदर्भ ज़रूरी है। ऐसे संकेत असली मैसेज में भी हो सकते हैं।",
        )
    else:
        summary = text(
            "The completed checks found no common warning signs. The message may still be unsafe.",
            "जिन जाँचों को पूरा किया गया, उनमें कोई आम चेतावनी संकेत नहीं मिला। फिर भी मैसेज असुरक्षित हो सकता है।",
        )

    recommendations = [
        text(
            "Verify unexpected requests using the organisation's official app, website, or a number you already trust.",
            "अनपेक्षित अनुरोध की पुष्टि संस्था के आधिकारिक ऐप, वेबसाइट या पहले से भरोसेमंद नंबर से करें।",
        ),
        text(
            "Keep one-time codes, PINs, and passwords private, even if a sender claims to be support staff.",
            "मैसेज भेजने वाला खुद को सहायता कर्मचारी बताए, तब भी OTP, PIN और पासवर्ड अपने तक रखें।",
        ),
    ]
    if any(indicator.name == "recruitment_fee" for indicator in indicators):
        recommendations.insert(0, text(
            "Verify the vacancy through the employer's official careers page before paying any recruitment or registration fee.",
            "भर्ती या रजिस्ट्रेशन फीस देने से पहले नियोक्ता की आधिकारिक करियर वेबसाइट पर नौकरी की पुष्टि करें।",
        ))

    return MessageScanReport(
        scan_id=uuid4().hex,
        created_at=datetime.now(UTC),
        assessment="suspicious" if suspicious else "inconclusive",
        language=estimate_language(prose),
        summary=summary,
        indicators=indicators,
        intelligence=intelligence,
        threat_categories=["malware_distribution"] if intelligence.status == "match" else [],
        embedded_urls=links.checked,
        checks=[
            Check(
                name="message_patterns", title=text("Message wording", "मैसेज के शब्द"), status="completed",
                detail=text(
                    "Applied text rules for urgency, account pressure, codes, payments, and hiring fees.",
                    "जल्दबाज़ी, खाता बंद होने के दबाव, कोड, भुगतान और भर्ती फीस से जुड़े शब्द जाँचे गए।",
                ),
            ),
            embedded_link_check(links),
            reputation,
            Check(
                name="model_inference", title=text("Trained model", "प्रशिक्षित मॉडल"), status="not_available",
                detail=text("No trained message model was used.", "किसी प्रशिक्षित मैसेज मॉडल का इस्तेमाल नहीं किया गया।"),
            ),
        ],
        recommendations=recommendations,
        limitations=[
            text(
                "Text patterns can miss scams or flag legitimate messages. Language is estimated from script and common words.",
                "शब्दों के पैटर्न कुछ ठगी पहचान नहीं पाते या असली मैसेज पर भी संकेत दिखा सकते हैं। भाषा का अनुमान लिपि और आम शब्दों से लगाया जाता है।",
            ),
            text(
                "This check cannot verify the sender. It does not open links, follow redirects, or inspect attachments.",
                "यह जाँच मैसेज भेजने वाले की पुष्टि नहीं करती। यह लिंक नहीं खोलती, रीडायरेक्ट का पीछा नहीं करती और अटैचमेंट नहीं जाँचती।",
            ),
        ],
    )
