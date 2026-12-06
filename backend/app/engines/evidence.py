from ..api.schemas import (
    Indicator,
    IndicatorName,
    IndicatorSource,
    LocalizedText,
    Severity,
)


def text(en: str, hi: str) -> LocalizedText:
    return LocalizedText(en=en, hi=hi)


def signal(
    name: IndicatorName,
    title: LocalizedText,
    evidence: LocalizedText,
    severity: Severity = "low",
    *,
    source: IndicatorSource = "rule_engine",
) -> Indicator:
    return Indicator(id=name, name=name, title=title, evidence=evidence, severity=severity, source=source)
