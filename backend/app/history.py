import asyncio
import hashlib
import logging
import re
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

import certifi
from psycopg import Error
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from .api.schemas import FeedbackRequest, SavedScanItem, ScanReport, TextScanReport

RETENTION = timedelta(days=30)
MAX_REPORTS = 50
KEY = re.compile(r"Bearer ([0-9a-f]{64})", flags=re.IGNORECASE | re.ASCII)
logger = logging.getLogger(__name__)
# Psycopg pool errors may include a connection string or the database's host or role name.
logging.getLogger("psycopg.pool").setLevel(logging.CRITICAL)


class HistoryUnavailable(Exception):
    pass


def owner_digest(authorization: str | None) -> str | None:
    match = KEY.fullmatch(authorization or "")
    return hashlib.sha256(bytes.fromhex(match[1])).hexdigest() if match else None


class History:
    def __init__(self, dsn: str, *, require_tls: bool) -> None:
        settings = conninfo_to_dict(dsn)
        options = {"connect_timeout": 2, "application_name": "trustlens", "row_factory": dict_row, "prepare_threshold": None}
        pool_timeout = 1
        self.transaction_timeout = 3
        if require_tls:
            # A managed database may need to resume before the first connection.
            options["connect_timeout"] = 5
            options["sslmode"] = "verify-full"
            options["sslrootcert"] = settings.get("sslrootcert") or certifi.where()
            pool_timeout = 6
            self.transaction_timeout = 8
        self.pool = AsyncConnectionPool(dsn, kwargs=options, open=False, min_size=0, max_size=4, timeout=pool_timeout, name="trustlens")

    @asynccontextmanager
    async def connection(
        self, owner: str | None = None, *, statement_timeout: int = 1500,
        transaction_timeout: float | None = None,
    ):
        timeout = self.transaction_timeout if transaction_timeout is None else transaction_timeout
        try:
            async with asyncio.timeout(timeout), self.pool.connection() as connection:
                await connection.execute("SELECT set_config('statement_timeout', %s, true)", (f"{statement_timeout}ms",))
                if owner is not None:
                    await connection.execute("SELECT set_config('trustlens.owner', %s, true)", (owner,))
                yield connection
        except (Error, TimeoutError):
            logger.warning("TrustLens history transaction failed.")
            raise HistoryUnavailable from None

    async def save(self, owner: str, report: ScanReport) -> bool:
        # The base report has no sender, destination, embedded links, or submitted content.
        safe_report = report.model_dump(mode="json", include=set(ScanReport.model_fields) - {"history_status"})
        if isinstance(report, TextScanReport):
            included = {item.name for item in report.indicators}
            for link in report.embedded_urls:
                for item in link.indicators:
                    if item.name not in included:
                        safe_report["indicators"].append(item.model_dump(mode="json"))
                        included.add(item.name)
        async with self.connection(owner) as connection:
            await connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (owner,))
            await connection.execute(
                """INSERT INTO public.trustlens_scan_reports (scan_id, owner_digest, created_at, expires_at, report)
                   VALUES (%s, %s, %s, %s, %s)""",
                (report.scan_id, owner, report.created_at, report.created_at + RETENTION, Jsonb(safe_report)),
            )
            await connection.execute(
                """DELETE FROM public.trustlens_scan_reports WHERE scan_id IN (
                    SELECT scan_id FROM public.trustlens_scan_reports WHERE owner_digest = %s
                    ORDER BY created_at DESC, scan_id DESC OFFSET %s
                )""", (owner, MAX_REPORTS),
            )
            # A report with an old created_at can be evicted by its own cap cleanup.
            cursor = await connection.execute(
                """SELECT 1 FROM public.trustlens_scan_reports
                   WHERE owner_digest = %s AND scan_id = %s AND expires_at > now()""",
                (owner, report.scan_id),
            )
            return await cursor.fetchone() is not None

    async def list(self, owner: str) -> list[SavedScanItem]:
        async with self.connection(owner) as connection:
            rows = await connection.execute(
                """SELECT scan_id, created_at, report->>'scan_type' AS scan_type, report->>'assessment' AS assessment
                   FROM public.trustlens_scan_reports WHERE owner_digest = %s AND expires_at > now()
                   ORDER BY created_at DESC, scan_id DESC LIMIT %s""", (owner, MAX_REPORTS),
            )
            return [SavedScanItem.model_validate(row) for row in await rows.fetchall()]

    async def get(self, owner: str, scan_id: str) -> ScanReport | None:
        async with self.connection(owner) as connection:
            cursor = await connection.execute(
                "SELECT report FROM public.trustlens_scan_reports WHERE owner_digest = %s AND scan_id = %s AND expires_at > now()",
                (owner, scan_id),
            )
            row = await cursor.fetchone()
            return ScanReport.model_validate(row["report"]) if row else None

    async def delete(self, owner: str, scan_id: str | None = None) -> None:
        async with self.connection(owner) as connection:
            await connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (owner,))
            if scan_id is None:
                await connection.execute("DELETE FROM public.trustlens_scan_reports WHERE owner_digest = %s", (owner,))
            else:
                await connection.execute(
                    "DELETE FROM public.trustlens_scan_reports WHERE owner_digest = %s AND scan_id = %s", (owner, scan_id),
                )

    async def feedback(self, owner: str, feedback: FeedbackRequest) -> bool:
        async with self.connection(owner) as connection:
            await connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (owner,))
            result = await connection.execute(
                """INSERT INTO public.trustlens_feedback (scan_id, verdict)
                   SELECT scan_id, %s FROM public.trustlens_scan_reports
                   WHERE owner_digest = %s AND scan_id = %s AND expires_at > now()
                   ON CONFLICT (scan_id) DO UPDATE
                   SET verdict = EXCLUDED.verdict, review_status = 'pending', updated_at = now()""",
                (feedback.verdict, owner, feedback.scan_id),
            )
            return result.rowcount == 1

    async def purge_expired(self) -> None:
        # Maintenance runs outside the request path and may need to delete a large batch.
        async with self.connection(statement_timeout=15_000, transaction_timeout=20) as connection:
            await connection.execute("SELECT public.trustlens_purge_expired()")

    async def load_feed(self) -> tuple[datetime, bytes, int] | None:
        async with self.connection(statement_timeout=5000) as connection:
            cursor = await connection.execute(
                "SELECT updated_at, digests, url_count FROM public.trustlens_feed_snapshots WHERE source = 'urlhaus'",
            )
            row = await cursor.fetchone()
            return (row["updated_at"], bytes(row["digests"]), row["url_count"]) if row else None

    async def save_feed(self, updated_at: datetime, digests: bytes, count: int) -> None:
        async with self.connection(statement_timeout=5000) as connection:
            await connection.execute(
                """INSERT INTO public.trustlens_feed_snapshots (source, updated_at, digests, url_count, refreshed_at)
                   VALUES ('urlhaus', %s, %s, %s, now())
                   ON CONFLICT (source) DO UPDATE
                   SET updated_at = EXCLUDED.updated_at, digests = EXCLUDED.digests,
                       url_count = EXCLUDED.url_count, refreshed_at = now()""",
                (updated_at, digests, count),
            )
