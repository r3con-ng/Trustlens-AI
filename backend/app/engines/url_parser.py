import ipaddress
import re
import unicodedata
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import idna

SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")
BRACKETED_HOST = re.compile(r"\[[0-9a-fA-F:.]+\](?::[0-9]+)?")
NUMERIC_LABEL = re.compile(r"(?:[0-9]+|0x[0-9a-f]*)")
DEFAULT_PORTS = {"http": 80, "https": 443}


class InvalidUrl(ValueError):
    pass


@dataclass(frozen=True)
class ParsedUrl:
    scheme: str
    hostname: str
    port: int | None
    path: str
    length: int
    ip_host: bool
    idn_host: bool
    has_userinfo: bool
    lookup_key: str = field(repr=False)


def parse_url(raw: str) -> ParsedUrl:
    # Reject characters that a browser or URL parser could silently remove or reinterpret.
    if any(unicodedata.category(character) in {"Cc", "Cf", "Cs"} for character in raw):
        raise InvalidUrl
    value = raw.strip()
    if not value or "\\" in value or any(character.isspace() for character in value):
        raise InvalidUrl

    has_scheme = SCHEME.match(value) is not None
    scheme_relative = value.startswith("//")
    if scheme_relative:
        candidate = f"https:{value}"
    elif has_scheme:
        candidate = value
    else:
        candidate = f"https://{value}"

    try:
        parsed = urlsplit(candidate)
        raw_host = parsed.hostname
        port = parsed.port
        if parsed.scheme not in {"http", "https"} or not raw_host:
            raise InvalidUrl

        userinfo, separator, authority = parsed.netloc.rpartition("@")
        if separator and (not (has_scheme or scheme_relative) or "@" in userinfo):
            raise InvalidUrl
        if authority.endswith(":"):
            raise InvalidUrl

        if authority.startswith("["):
            if not BRACKETED_HOST.fullmatch(authority):
                raise InvalidUrl
            hostname = str(ipaddress.IPv6Address(raw_host))
            key_host = f"[{hostname}]"
            ip_host = True
        else:
            # A trailing dot is the same DNS name; canonicalize it in the exact-match key too.
            key_host = idna.encode(raw_host, uts46=True, std3_rules=True).decode("ascii").removesuffix(".")
            hostname = key_host
            try:
                ipaddress.IPv4Address(hostname)
                ip_host = True
            except ValueError:
                # Reject alternative numeric host syntax instead of reporting it as a domain.
                if NUMERIC_LABEL.fullmatch(hostname.rsplit(".", 1)[-1]):
                    raise InvalidUrl from None
                ip_host = False
    except ValueError as exc:
        raise InvalidUrl from exc

    if not (has_scheme or scheme_relative or ip_host or "." in hostname or hostname == "localhost"):
        raise InvalidUrl

    # Keep the path and query as written to avoid matching a different resource.
    # Credentials before '@' do not change the destination host, so they are omitted from
    # the reputation key; otherwise adding userinfo would let a listed URL evade a match.
    # The userinfo indicator still reports their presence without exposing their value.
    key_port = f":{port}" if port is not None and port != DEFAULT_PORTS[parsed.scheme] else ""
    key_query = f"?{parsed.query}" if "?" in value.partition("#")[0] else ""
    lookup_key = f"{parsed.scheme}://{key_host}{key_port}{parsed.path or '/'}{key_query}"
    return ParsedUrl(
        scheme=parsed.scheme,
        hostname=hostname,
        port=port,
        path=parsed.path,
        length=len(value),
        ip_host=ip_host,
        idn_host=not raw_host.isascii() or any(label.startswith("xn--") for label in hostname.split(".")),
        has_userinfo=bool(separator),
        lookup_key=lookup_key,
    )
