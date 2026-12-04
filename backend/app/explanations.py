import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Annotated

import httpx
from pydantic import BaseModel, ConfigDict, Field
from starlette.types import Scope

from .api.schemas import Check, ScanReport, TextScanReport
from .engines.evidence import text
from .limits import RequestLimits

logger = logging.getLogger(__name__)
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
PROMPT_VERSION = "evidence-order-1"
MAX_RESPONSE_BYTES = 16 * 1024
TITLE = text("Evidence priorities · OpenRouter", "पहले क्या जाँचें · OpenRouter")
SYSTEM_PROMPT = (
    'Rank up to three of the supplied evidence codes by what a reader should verify first. '
    'Return JSON only: {"priorities":["code"]}. Use only the listed codes, with no repeats. '
    'Do not add facts, risk assessments, or advice.'
)


class ExplanationPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    priorities: Annotated[list[Annotated[str, Field(max_length=48)]], Field(min_length=1, max_length=3)]


@dataclass(frozen=True)
class OpenRouter:
    model: str
    key: str = field(repr=False)

    @property
    def models(self) -> list[str]:
        """Ordered fallbacks; TrustLens asks each in turn until one answers."""
        return [name for name in (part.strip() for part in self.model.split(",")) if name]

    async def _ask(self, client: httpx.AsyncClient, model: str, evidence: list[dict[str, str]]) -> list[str]:
        async with client.stream(
            "POST", ENDPOINT, headers={"Authorization": f"Bearer {self.key}", "Accept-Encoding": "identity"},
            json={
                "model": model, "max_tokens": 180, "temperature": 0,
                "response_format": {"type": "json_object"},
                "provider": {"data_collection": "deny"},
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps(evidence, separators=(",", ":"))},
                ],
            },
        ) as response:
            body = bytearray()
            async for chunk in response.aiter_bytes(4096):
                body.extend(chunk)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise ValueError("Explanation response too large")
            if response.is_error:
                # A streamed response is closed and unread when this context exits, so
                # attach the captured body to a buffered copy for the caller's diagnostics.
                raise httpx.HTTPStatusError(
                    f"OpenRouter returned HTTP {response.status_code} {response.reason_phrase}",
                    request=response.request,
                    response=httpx.Response(
                        response.status_code, content=bytes(body), request=response.request,
                    ),
                )
        try:
            content = json.loads(body)["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            # A truncated or empty completion arrives with a 200 and no usable content.
            raise ValueError(f"Unusable completion from {model}") from exc
        result = ExplanationPlan.model_validate_json(content)
        allowed = {item["code"] for item in evidence}
        if not set(result.priorities) <= allowed or len(set(result.priorities)) != len(result.priorities):
            raise ValueError("Explanation referenced unknown or duplicate evidence")
        return result.priorities

    async def prioritize(self, evidence: list[dict[str, str]], *, transport: httpx.AsyncBaseTransport | None = None) -> tuple[str, list[str]]:
        failure: Exception | None = None
        async with asyncio.timeout(7), httpx.AsyncClient(transport=transport, timeout=4, trust_env=False) as client:
            for model in self.models:
                try:
                    return model, await self._ask(client, model, evidence)
                except (httpx.HTTPError, TimeoutError, ValueError) as exc:
                    failure = exc
        raise failure or ValueError("No OpenRouter model is configured")


def explanation_unavailable() -> Check:
    return Check(
        name="evidence_explanation", title=TITLE, status="not_available",
        detail=text("Evidence ordering was unavailable. The findings and assessment are unchanged.",
                    "संकेतों की प्राथमिकता तय नहीं हो सकी। मिले संकेत और नतीजा वही हैं।"),
    )


async def explain_report(report: ScanReport, provider: OpenRouter, *, limiter: RequestLimits | None, scope: Scope) -> None:
    indicators = list(report.indicators)
    if isinstance(report, TextScanReport):
        indicators.extend(indicator for link in report.embedded_urls for indicator in link.indicators)
    indicators_by_code = {indicator.name: indicator for indicator in indicators}
    if len(indicators_by_code) < 2:
        report.checks.append(Check(
            name="evidence_explanation", title=TITLE, status="not_applicable",
            detail=text("There were fewer than two findings to prioritize.", "प्राथमिकता तय करने के लिए दो से कम संकेत मिले।"),
        ))
        return
    if limiter and limiter.retry_after(scope, explanation=True) is not None:
        report.checks.append(explanation_unavailable())
        return
    request = [{"code": indicator.name, "source": indicator.source, "severity": indicator.severity}
               for indicator in indicators_by_code.values()]
    try:
        model_used, priorities = await provider.prioritize(request)
        titles = [indicators_by_code[code].title for code in priorities]
        detail = text(
            f"Review first: {', '.join(item.en for item in titles)}. Model: {model_used} ({PROMPT_VERSION}).",
            f"पहले देखें: {', '.join(item.hi for item in titles)}। मॉडल: {model_used} ({PROMPT_VERSION})।",
        )
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError, IndexError, RecursionError) as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        # Provider messages never echo submitted content; truncate them for privacy and log size.
        detail = getattr(getattr(exc, "response", None), "text", "") or str(exc)
        detail = detail.strip().splitlines()[0][:200] if detail.strip() else ""
        logger.warning(json.dumps({
            "event": "explanation_unavailable", "error_type": type(exc).__name__,
            "provider_status": status, "provider_detail": detail, "models": provider.models,
        }))
        report.checks.append(explanation_unavailable())
    else:
        report.checks.append(Check(name="evidence_explanation", title=TITLE, status="completed", detail=detail))
