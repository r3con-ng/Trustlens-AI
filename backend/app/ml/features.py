import re
from collections import Counter
from math import log2, sqrt
from urllib.parse import unquote
from zlib import crc32

from ..engines.embedded_urls import URL_CANDIDATE
from ..engines.message_patterns import normalize_prose
from ..engines.url_engine import SENSITIVE_WORDS, SHORTENERS
from ..engines.url_parser import DEFAULT_PORTS, ParsedUrl

URL_FEATURES = (
    "length", "host_length", "host_labels", "host_digit_fraction", "host_hyphens", "host_entropy",
    "path_length", "path_depth", "path_digit_fraction", "path_escapes", "path_entropy", "query_length",
    "query_fields", "has_ip", "has_idn", "has_userinfo", "uses_https", "nondefault_port", "shortener",
    "sensitive_words", "has_subdomain_www",
)
TEXT_DIMENSIONS = 4096
FEATURE_SCHEMA = {"url": "url-lexical-1", "message": "message-hashed-1"}
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[^\W\d_]{2,}")
DIGITS = re.compile(r"\d+(?:[ -]\d+)*")


def entropy(value: str) -> float:
    return -sum((count / len(value)) * log2(count / len(value)) for count in Counter(value).values())


def digit_fraction(value: str) -> float:
    return sum(char.isdigit() for char in value) / max(len(value), 1)


def url_features(url: ParsedUrl) -> tuple[float, ...]:
    _, _, query = url.lookup_key.partition("?")
    words = set(re.findall(r"[a-z0-9]+", f"{url.hostname} {unquote(url.path).lower()}"))
    return (
        url.length, len(url.hostname), len(url.hostname.split(".")), digit_fraction(url.hostname),
        url.hostname.count("-"), entropy(url.hostname), len(url.path), url.path.count("/"),
        digit_fraction(url.path), url.path.count("%"), entropy(url.path), len(query),
        len(query.split("&")) if query else 0, float(url.ip_host), float(url.idn_host), float(url.has_userinfo),
        float(url.scheme == "https"), float(url.port is not None and url.port != DEFAULT_PORTS[url.scheme]),
        float(url.hostname in SHORTENERS), len(words & SENSITIVE_WORDS), float(url.hostname.startswith("www.")),
    )


def redact_message(text: str) -> str:
    normalized = normalize_prose(text)
    without_email = EMAIL.sub(" emailtoken ", normalized)
    without_url = URL_CANDIDATE.sub(" urltoken ", without_email)
    return " ".join(DIGITS.sub(" numbertoken ", without_url).split())[:1500]


def message_features(redacted: str) -> dict[int, float]:
    text = f" {redacted} "
    counts: Counter[int] = Counter()
    for size in (3, 4, 5):
        for position in range(len(text) - size + 1):
            feature = crc32(text[position:position + size].encode("utf-8")) % TEXT_DIMENSIONS
            counts[feature] += 1
    values = {feature: 1 + log2(count) for feature, count in counts.items()}
    norm = sqrt(sum(value ** 2 for value in values.values()))
    return {feature: value / norm for feature, value in values.items()}
