from hashlib import blake2s
from ipaddress import ip_address
from math import ceil
from secrets import token_bytes
from time import monotonic

from starlette.datastructures import Headers
from starlette.types import Scope

EXPLANATION_LIMIT = 3
EXPLANATION_TOTAL = 20
HISTORY_LIMIT = 30


class RequestLimits:
    """Bounded per-process windows. Deployment-wide quotas belong at the edge."""

    def __init__(self, api_limit: int = 60, *, vercel: bool = False) -> None:
        self.api_limit = api_limit
        self.vercel = vercel
        self.salt = token_bytes(16)
        self.started = monotonic()
        self.counts: dict[tuple[str, bytes], int] = {}

    def client(self, scope: Scope) -> bytes:
        address = (scope.get("client") or ("unknown", 0))[0]
        if self.vercel:
            forwarded = Headers(scope=scope).get("x-vercel-forwarded-for", "")
            try:
                address = str(ip_address(forwarded))
            except ValueError:
                pass
        return blake2s(address.encode(), key=self.salt, digest_size=16).digest()

    def retry_after(self, scope: Scope, *, explanation: bool = False) -> int | None:
        client = self.client(scope)
        if explanation:
            return self._use((("explanation", client), EXPLANATION_LIMIT), (("total_explanations", b""), EXPLANATION_TOTAL))
        return self._use((("api", client), self.api_limit))

    def history_retry_after(self, owner: str) -> int | None:
        key = blake2s(bytes.fromhex(owner), key=self.salt, digest_size=16).digest()
        return self._use((("history", key), HISTORY_LIMIT))

    def _use(self, *buckets: tuple[tuple[str, bytes], int]) -> int | None:
        now = monotonic()
        if now - self.started >= 60:
            self.counts.clear()
            self.started = now
        new_buckets = sum(key not in self.counts for key, _ in buckets)
        if len(self.counts) + new_buckets > 8192 or any(self.counts.get(key, 0) >= limit for key, limit in buckets):
            return max(1, ceil(60 - (now - self.started)))
        for key, _ in buckets:
            self.counts[key] = self.counts.get(key, 0) + 1
        return None
