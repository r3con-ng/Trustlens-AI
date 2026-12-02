"""Promotion rules for bundled model artifacts.

An artifact may only contribute evidence when its registry entry carries an explicit,
reviewed approval and the recorded evaluation passes the out-of-source and multilingual
gates below. The runtime loader fails closed, and the test suite runs the same check
against the checked-in evaluation so an inadequate artifact cannot be promoted silently.
"""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

DEFAULT_EVALUATION = Path(__file__).resolve().parents[3] / "ml" / "evaluation.json"

MIN_OUT_OF_SOURCE_SAMPLES = 1000
MIN_OUT_OF_SOURCE_POSITIVES = 100
MIN_OUT_OF_SOURCE_RECALL = 0.85
MIN_OUT_OF_SOURCE_PRECISION = 0.85
MIN_HARD_NEGATIVE_SAMPLES = 50
MAX_HARD_NEGATIVE_FALSE_POSITIVE_RATE = 0.05
MIN_LANGUAGE_SAMPLES = 100
MIN_NON_ENGLISH_LANGUAGES = 2
MIN_LANGUAGE_RECALL = 0.85
MIN_LANGUAGE_F1 = 0.80
MIN_AUDIT_SAMPLES = 20
MIN_AUDIT_LANGUAGES = 2
MIN_AUDIT_RECALL = 0.80


@dataclass(frozen=True)
class PromotionCheck:
    approved: bool
    reasons: tuple[str, ...]


def evaluation_digest(path: Path = DEFAULT_EVALUATION) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def training_registry_entry(sha256: str) -> dict[str, object]:
    """Registry entry written by ordinary training: never approved for evidence.

    Training can record a checksum and the artifact bytes, but it must not add the
    reviewed approval fields. Promotion therefore always requires a separate review.
    """
    return {"sha256": sha256, "supporting": False}


def _metric(block: Mapping[str, Any], name: str) -> float | None:
    value = block.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _check_approval(entry: Mapping[str, Any], digest: str, reasons: list[str]) -> None:
    approval = entry.get("approval")
    if not isinstance(approval, Mapping):
        reasons.append("explicit reviewed approval is missing")
        return
    if approval.get("reviewed") is not True:
        reasons.append("approval is not marked reviewed")
    reviewer = approval.get("reviewer")
    if not isinstance(reviewer, str) or not reviewer.strip():
        reasons.append("approval has no named reviewer")
    reviewed_at = approval.get("reviewed_at")
    if not isinstance(reviewed_at, str):
        reasons.append("approval has no review date")
    else:
        try:
            date.fromisoformat(reviewed_at)
        except ValueError:
            reasons.append("approval review date is not ISO 8601")
    if approval.get("evaluation_sha256") != digest:
        reasons.append("approval does not match the current evaluation artifact")


def _check_out_of_source(block: Any, label: str, reasons: list[str]) -> None:
    if not isinstance(block, Mapping):
        reasons.append(f"{label} metrics are missing")
        return
    samples = _metric(block, "samples")
    positives = _metric(block, "positives")
    recall = _metric(block, "recall")
    precision = _metric(block, "precision")
    if samples is None or samples < MIN_OUT_OF_SOURCE_SAMPLES:
        reasons.append(f"{label} needs at least {MIN_OUT_OF_SOURCE_SAMPLES} samples")
    if positives is None or positives < MIN_OUT_OF_SOURCE_POSITIVES:
        reasons.append(f"{label} needs at least {MIN_OUT_OF_SOURCE_POSITIVES} positive samples")
    if recall is None or recall < MIN_OUT_OF_SOURCE_RECALL:
        reasons.append(f"{label} recall is below {MIN_OUT_OF_SOURCE_RECALL:.0%}")
    if precision is None or precision < MIN_OUT_OF_SOURCE_PRECISION:
        reasons.append(f"{label} precision is below {MIN_OUT_OF_SOURCE_PRECISION:.0%}")


def _check_hard_negatives(block: Any, reasons: list[str]) -> None:
    if not isinstance(block, Mapping):
        reasons.append("hard-negative metrics are missing")
        return
    samples = _metric(block, "samples")
    false_positive_rate = _metric(block, "false_positive_rate")
    if samples is None or samples < MIN_HARD_NEGATIVE_SAMPLES:
        reasons.append(f"hard-negative set needs at least {MIN_HARD_NEGATIVE_SAMPLES} samples")
    if false_positive_rate is None or false_positive_rate > MAX_HARD_NEGATIVE_FALSE_POSITIVE_RATE:
        reasons.append(
            f"hard-negative false-positive rate exceeds {MAX_HARD_NEGATIVE_FALSE_POSITIVE_RATE:.0%}"
        )


def _blocks(value: Any) -> dict[str, Mapping[str, Any]]:
    if not isinstance(value, Mapping):
        return {}
    return {str(name): block for name, block in value.items() if isinstance(block, Mapping)}


def _check_multilingual(evaluation: Mapping[str, Any], reasons: list[str]) -> None:
    languages = _blocks(evaluation.get("test_by_estimated_language"))
    adequate = 0
    for language, block in languages.items():
        if language == "en":
            continue
        samples = _metric(block, "samples")
        recall = _metric(block, "recall")
        f1 = _metric(block, "f1")
        if (
            samples is not None and samples >= MIN_LANGUAGE_SAMPLES
            and recall is not None and recall >= MIN_LANGUAGE_RECALL
            and f1 is not None and f1 >= MIN_LANGUAGE_F1
        ):
            adequate += 1
    if adequate < MIN_NON_ENGLISH_LANGUAGES:
        reasons.append(
            f"multilingual test needs {MIN_NON_ENGLISH_LANGUAGES} non-English languages "
            f"with at least {MIN_LANGUAGE_SAMPLES} samples, {MIN_LANGUAGE_RECALL:.0%} recall "
            f"and {MIN_LANGUAGE_F1:.0%} F1"
        )

    audit = _blocks(evaluation.get("synthetic_language_audit"))
    audited = 0
    for language, block in audit.items():
        if language == "en":
            continue
        model = block.get("model")
        if not isinstance(model, Mapping):
            continue
        samples = _metric(model, "samples")
        recall = _metric(model, "recall")
        if samples is not None and samples >= MIN_AUDIT_SAMPLES and recall is not None and recall >= MIN_AUDIT_RECALL:
            audited += 1
    if audited < MIN_AUDIT_LANGUAGES:
        reasons.append(
            f"language audit needs {MIN_AUDIT_LANGUAGES} non-English languages "
            f"with at least {MIN_AUDIT_SAMPLES} samples and {MIN_AUDIT_RECALL:.0%} recall"
        )


def check_promotion(
    kind: str,
    evaluation: Mapping[str, Any],
    entry: Mapping[str, Any],
    evaluation_sha256: str,
) -> PromotionCheck:
    reasons: list[str] = []
    _check_approval(entry, evaluation_sha256, reasons)
    if evaluation.get("validation_passed") is not True:
        reasons.append("validation gate did not pass")
    if evaluation.get("same_source_gate_passed") is not True:
        reasons.append("same-source gate did not pass")

    if kind == "url":
        _check_out_of_source(evaluation.get("later_source_transfer"), "out-of-source transfer", reasons)
        _check_hard_negatives(evaluation.get("synthetic_hard_negatives"), reasons)
    elif kind == "message":
        _check_out_of_source(evaluation.get("out_of_source"), "out-of-source transfer", reasons)
        _check_multilingual(evaluation, reasons)
    else:
        reasons.append(f"unknown model kind {kind!r}")

    return PromotionCheck(approved=not reasons, reasons=tuple(reasons))
