import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

from ..api.schemas import (
    MAX_URL_LENGTH,
    Check,
    EmbeddedUrl,
    Intelligence,
    UrlhausIntelligence,
)
from ..intelligence.urlhaus import UrlhausFeed
from .evidence import text
from .url_engine import inspect_url, reputation_check
from .url_parser import InvalidUrl

MAX_EMBEDDED_URLS = 5

# Read common pasted links, including Unicode domains, without resolving them.
ADDRESS_CHAR = r"""[^\s<>{}\"“”‘’।॥,;]"""
DOMAIN_START = r"(?:[^\W_][\w\u0900-\u0963\u0966-\u097f-]*\.)+[^\W\d_]"
IPV4_START = r"(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9])"
URL_CANDIDATE = re.compile(
    rf"(?<![\w@/])https?://{ADDRESS_CHAR}*"
    rf"|(?<![\w@/.:+%-])(?://{ADDRESS_CHAR}+|(?={DOMAIN_START}|{IPV4_START}){ADDRESS_CHAR}+)",
    re.IGNORECASE,
)


@dataclass
class EmbeddedLinks:
    prose: str
    checked: list[EmbeddedUrl] = field(default_factory=list)
    skipped: int = 0


def remove_wrapping_punctuation(candidate: str) -> str:
    address = candidate.rstrip(".,!?:*'")
    for opening, closing in (("(", ")"), ("[", "]")):
        trailing = len(address) - len(address.rstrip(closing))
        unmatched = address.count(closing) - address.count(opening)
        if trailing and unmatched > 0:
            address = address[:-min(trailing, unmatched)]
    return address


def inspect_embedded_links(content: str, feed: UrlhausFeed | None = None) -> EmbeddedLinks:
    links = EmbeddedLinks(prose=URL_CANDIDATE.sub(" ", content))
    seen: set[str] = set()
    for match in URL_CANDIDATE.finditer(content):
        address = remove_wrapping_punctuation(match.group())
        if address in seen:
            continue
        seen.add(address)
        if len(links.checked) == MAX_EMBEDDED_URLS or len(address) > MAX_URL_LENGTH:
            links.skipped += 1
            continue
        try:
            links.checked.append(inspect_url(address, feed))
        except InvalidUrl:
            links.skipped += 1
    return links


def embedded_reputation(links: EmbeddedLinks, feed: UrlhausFeed | None) -> tuple[Intelligence | UrlhausIntelligence, Check]:
    if feed is None:
        result = Intelligence()
        return result, reputation_check(result)
    if not links.checked:
        return Intelligence(), Check(
            name="reputation", title=text("URLhaus reputation", "URLhaus सुरक्षा रिकॉर्ड"), status="not_applicable",
            detail=text("There were no supported embedded addresses to look up.", "सूची में खोजने के लिए कोई मान्य लिंक नहीं मिला।"),
        )
    matched = any(indicator.source == "urlhaus" for link in links.checked for indicator in link.indicators)
    status = "match" if matched else "no_match" if feed.is_current(datetime.now(UTC)) else "unavailable"
    result = UrlhausIntelligence(status=status, feed_updated_at=feed.updated_at)
    check = reputation_check(result, embedded=True)
    if links.skipped and status != "unavailable":
        check.status = "partial"
    return result, check


def embedded_link_check(links: EmbeddedLinks, *, transcript: bool = False) -> Check:
    subject = text("transcript", "लिखित बातचीत") if transcript else text("message", "मैसेज")
    count = len(links.checked)
    if links.skipped:
        status = "partial" if count else "not_available"
        detail = text(
            f"Addresses checked: {count}. Skipped: {links.skipped}. "
            f"Up to {MAX_EMBEDDED_URLS} supported addresses can be checked per {subject.en}.",
            f"जाँचे गए पते: {count}। छूटे हुए पते: {links.skipped}। "
            f"एक {subject.hi} में अधिकतम {MAX_EMBEDDED_URLS} मान्य वेब पते जाँचे जा सकते हैं।",
        )
    elif count:
        status = "completed"
        detail = text(
            f"Checked the structure of {count} web address(es). The destinations were not opened.",
            f"{count} वेब पते की बनावट जाँची गई। लिंक वाली साइटें नहीं खोली गईं।",
        )
    else:
        status = "not_applicable"
        detail = text(
            f"No web addresses were recognized in the {subject.en}.",
            f"{subject.hi} में कोई वेब पता पहचान में नहीं आया।",
        )
    return Check(
        name="embedded_url_structure",
        title=text(f"Links in the {subject.en}", f"{subject.hi} में दिए लिंक"),
        status=status,
        detail=detail,
    )
