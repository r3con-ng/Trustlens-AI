import re
from datetime import UTC, datetime
from urllib.parse import unquote
from uuid import uuid4

from ..api.schemas import (
    Check,
    EmbeddedUrl,
    Indicator,
    Intelligence,
    UrlhausIntelligence,
    UrlScanReport,
    UrlTarget,
)
from ..intelligence.urlhaus import UrlhausFeed
from .evidence import signal, text
from .url_parser import DEFAULT_PORTS, ParsedUrl, parse_url

SENSITIVE_WORDS = {"login", "verify", "verification", "secure", "account", "update", "password", "payment", "claim", "offer"}
SHORTENERS = {"bit.ly", "t.co", "tinyurl.com", "is.gd", "ow.ly"}

REPUTATION_DETAILS = {
    "not_configured": (
        "not_configured",
        "URLhaus is unavailable until a local feed is configured.",
        "स्थानीय सूची सेट होने तक URLhaus की जाँच उपलब्ध नहीं है।",
    ),
    "unavailable": (
        "not_available",
        "The local URLhaus feed is missing, invalid, or out of date.",
        "URLhaus की स्थानीय सूची नहीं मिली, अमान्य है या पुरानी है।",
    ),
    "match": (
        "completed",
        "Match in the local URLhaus feed.",
        "यह पता URLhaus की स्थानीय सूची में मिला।",
    ),
    "no_match": (
        "completed",
        "No match in the local URLhaus feed. This does not establish that the address is safe.",
        "URLhaus की स्थानीय सूची में यह पता नहीं मिला। इससे पते के सुरक्षित होने की पुष्टि नहीं होती।",
    ),
}


def reputation_check(intelligence: Intelligence | UrlhausIntelligence, *, embedded: bool = False) -> Check:
    status, en, hi = REPUTATION_DETAILS[intelligence.status]
    if embedded and intelligence.status == "match":
        en, hi = "A checked address matched the local URLhaus feed.", "जाँचा गया एक पता URLhaus की स्थानीय सूची में मिला।"
    elif embedded and intelligence.status == "no_match":
        en = "None of the checked addresses matched the local URLhaus feed. Their safety is still unknown."
        hi = "जाँचे गए पते URLhaus की स्थानीय सूची में नहीं मिले। उनकी सुरक्षा की पुष्टि नहीं हुई है।"
    if isinstance(intelligence, UrlhausIntelligence) and intelligence.feed_updated_at is not None:
        updated = intelligence.feed_updated_at.strftime("%Y-%m-%d %H:%M:%S UTC")
        en += f" Feed updated: {updated}."
        hi += f" सूची अपडेट हुई: {updated}।"
    return Check(
        name="reputation",
        title=text("URLhaus reputation", "URLhaus सुरक्षा रिकॉर्ड"),
        status=status,
        detail=text(en, hi),
    )


def collect_indicators(url: ParsedUrl) -> list[Indicator]:
    indicators = []
    if url.has_userinfo:
        indicators.append(signal(
            "embedded_userinfo",
            text("User information before the host", "होस्ट से पहले उपयोगकर्ता की जानकारी"),
            text(
                "An @ separates user information from the actual host. Verify the host shown above.",
                "@ से पहले उपयोगकर्ता की जानकारी है। ऊपर दिखाया गया होस्ट जाँचें; लिंक उसी होस्ट के लिए है।",
            ),
            severity="medium",
        ))
    if url.scheme == "http":
        indicators.append(signal(
            "unencrypted_connection",
            text("HTTP address", "HTTP पता"),
            text(
                "The address starts with HTTP, which does not encrypt the connection.",
                "पता HTTP से शुरू होता है। HTTP कनेक्शन को एन्क्रिप्ट नहीं करता।",
            ),
        ))
    if url.ip_host:
        indicators.append(signal(
            "ip_address_host",
            text("IP address as the host", "होस्ट के तौर पर IP पता"),
            text(
                "The host is a numeric IP address rather than a named domain.",
                "होस्ट किसी डोमेन का नाम नहीं, बल्कि अंकों वाला IP पता है।",
            ),
        ))
    elif len(url.hostname.split(".")) >= 5:
        indicators.append(signal(
            "many_hostname_labels",
            text("Many parts in the hostname", "होस्ट नाम के कई हिस्से"),
            text(
                "The hostname has at least five dot-separated parts. A familiar name in just one part does not establish who runs the site.",
                "होस्ट नाम में बिंदुओं से अलग किए गए कम से कम पाँच हिस्से हैं। सिर्फ़ एक हिस्से में जाना-पहचाना नाम होने से साइट के मालिक की पुष्टि नहीं होती।",
            ),
        ))
    if url.length > 100:
        indicators.append(signal(
            "long_url",
            text("Long address", "लंबा पता"),
            text(
                "The address is over 100 characters. Long links are common and can make the destination harder to read.",
                "पता 100 वर्णों से लंबा है। लंबे लिंक आम हैं और उनमें असली पता पढ़ना मुश्किल हो सकता है।",
            ),
        ))
    if url.idn_host:
        indicators.append(signal(
            "internationalized_domain",
            text("Internationalized hostname", "अंतरराष्ट्रीय होस्ट नाम"),
            text(
                "The host uses Unicode or its ASCII encoding. Domains in other scripts are legitimate, but some characters can look alike.",
                "होस्ट में यूनिकोड या उसका ASCII रूप है। दूसरी लिपियों वाले डोमेन सामान्य हैं, लेकिन कुछ वर्ण एक जैसे दिख सकते हैं।",
            ),
        ))

    words = set(re.findall(r"[a-z0-9]+", f"{url.hostname} {unquote(url.path).lower()}"))
    matched_words = sorted(SENSITIVE_WORDS & words)
    if matched_words:
        examples = ", ".join(matched_words[:4])
        indicators.append(signal(
            "sensitive_action_words",
            text("Wording about sensitive actions", "संवेदनशील कामों से जुड़े शब्द"),
            text(
                f"The host or path includes words such as {examples}. These words are common on legitimate sites too.",
                f"होस्ट या पाथ में {examples} जैसे शब्द हैं। ऐसे शब्द असली साइटों पर भी आम हैं।",
            ),
        ))
    if url.hostname in SHORTENERS:
        indicators.append(signal(
            "shortened_link",
            text("Link-shortening service", "लिंक छोटा करने वाली सेवा"),
            text(
                "This service can redirect to a different site. The final destination was not checked.",
                "यह सेवा किसी दूसरी साइट पर भेज सकती है। अंतिम साइट की जाँच नहीं हुई।",
            ),
        ))
    if url.port is not None and url.port != DEFAULT_PORTS[url.scheme]:
        indicators.append(signal(
            "unusual_port",
            text("Non-default port", "गैर-मानक पोर्ट"),
            text(
                f"The address specifies port {url.port} instead of the default for {url.scheme.upper()}.",
                f"पते में {url.scheme.upper()} के सामान्य पोर्ट की जगह पोर्ट {url.port} दिया गया है।",
            ),
        ))
    return indicators


def _inspect_url(url: ParsedUrl) -> EmbeddedUrl:
    indicators = collect_indicators(url)
    names = {indicator.name for indicator in indicators}
    suspicious = url.has_userinfo or {"ip_address_host", "sensitive_action_words"} <= names
    return EmbeddedUrl(
        target=UrlTarget(hostname=url.hostname, port=url.port),
        assessment="suspicious" if suspicious else "inconclusive",
        indicators=indicators,
    )


def urlhaus_indicator() -> Indicator:
    return signal(
        "urlhaus_match",
        text("URLhaus malware listing", "URLhaus की मैलवेयर सूची में दर्ज"),
        text(
            "URLhaus lists this address for distributing malware. The entry may reflect past activity.",
            "URLhaus में यह पता मैलवेयर बाँटने के लिए दर्ज है। यह जानकारी पुरानी गतिविधि की भी हो सकती है।",
        ),
        severity="medium",
        source="urlhaus",
    )


def inspect_url(raw_url: str, urlhaus_feed: UrlhausFeed | None = None) -> EmbeddedUrl:
    url = parse_url(raw_url)
    inspection = _inspect_url(url)
    if urlhaus_feed is not None and urlhaus_feed.lookup(url.lookup_key, datetime.now(UTC)).status == "match":
        inspection.assessment = "suspicious"
        inspection.indicators.append(urlhaus_indicator())
    return inspection


def analyze_url(raw_url: str, urlhaus_feed: UrlhausFeed | None = None) -> UrlScanReport:
    return analyze_parsed_url(parse_url(raw_url), urlhaus_feed)


def analyze_parsed_url(url: ParsedUrl, urlhaus_feed: UrlhausFeed | None) -> UrlScanReport:
    inspection = _inspect_url(url)
    now = datetime.now(UTC)
    intelligence = urlhaus_feed.lookup(url.lookup_key, now) if urlhaus_feed is not None else Intelligence()
    assessment = inspection.assessment
    threat_categories = []
    # Weak URL characteristics never add up to a numeric score or a clean verdict.
    if intelligence.status == "match":
        assessment = "suspicious"
        threat_categories.append("malware_distribution")
        inspection.indicators.append(urlhaus_indicator())
        summary = text(
            "This address matches a URLhaus malware listing. Avoid opening it.",
            "यह पता URLhaus की मैलवेयर सूची में मिला। इसे खोलने से बचें।",
        )
    elif assessment == "suspicious":
        summary = text(
            "The structure of this address deserves a closer look. Verify the destination independently before using it.",
            "इस पते की बनावट पर ध्यान देने की ज़रूरत है। लिंक का इस्तेमाल करने से पहले किसी भरोसेमंद ज़रिए से उसका पता सत्यापित करें।",
        )
    elif inspection.indicators:
        summary = text(
            "Some features are worth checking, but they also appear in legitimate links.",
            "कुछ संकेत जाँचने लायक हैं, लेकिन वे असली लिंक में भी दिखाई देते हैं।",
        )
    else:
        summary = text(
            "No common warning signs were found in the address. Its safety is still unknown.",
            "पते में कोई आम चेतावनी संकेत नहीं मिला। फिर भी लिंक की सुरक्षा की पुष्टि नहीं हुई है।",
        )

    return UrlScanReport(
        scan_id=uuid4().hex,
        created_at=now,
        assessment=assessment,
        target=inspection.target,
        summary=summary,
        threat_categories=threat_categories,
        indicators=inspection.indicators,
        intelligence=intelligence,
        checks=[
            Check(
                name="link_structure",
                title=text("Address structure", "पते की बनावट"),
                status="completed",
                detail=text(
                    "Checked the text of the address for URL patterns.",
                    "पते के टेक्स्ट में URL के जाने-पहचाने संकेत जाँचे गए।",
                ),
            ),
            reputation_check(intelligence),
            Check(
                name="model_inference",
                title=text("Trained model", "प्रशिक्षित मॉडल"),
                status="not_available",
                detail=text("No trained URL model was used.", "किसी प्रशिक्षित URL मॉडल का इस्तेमाल नहीं किया गया।"),
            ),
        ],
        recommendations=[
            text(
                "If a link claims to be from an organisation, open its official app or type its known address yourself.",
                "अगर लिंक किसी संस्था के नाम से आया है, तो उसका आधिकारिक ऐप खोलें या उसका जाना-पहचाना पता खुद टाइप करें।",
            ),
            text(
                "Verify the site independently before entering a password, one-time code or payment details.",
                "पासवर्ड, OTP या भुगतान की जानकारी भरने से पहले किसी भरोसेमंद ज़रिए से साइट की पुष्टि करें।",
            ),
        ],
        limitations=[
            text(
                "The scanner did not open the site, follow redirects, or inspect the page or its HTTPS certificate.",
                "स्कैनर ने साइट नहीं खोली, रीडायरेक्ट का पीछा नहीं किया और पेज या उसका HTTPS प्रमाणपत्र नहीं जाँचा।",
            ),
            text(
                "A link can be harmful even when the address looks ordinary.",
                "पता सामान्य दिखने पर भी लिंक नुकसानदेह हो सकता है।",
            ),
        ],
    )
