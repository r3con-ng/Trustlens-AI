import json
import shutil

import pytest

from backend.app.ml.models import ARTIFACTS, load_models
from backend.app.ml.promotion import (
    DEFAULT_EVALUATION,
    check_promotion,
    evaluation_digest,
    training_registry_entry,
)

pytestmark = pytest.mark.anyio


async def test_bundled_model_artifacts_run_in_shadow_even_when_supporting_is_requested(client, running_client):
    live, state = running_client
    state["models"] = load_models("supporting")
    assert set(state["models"].classifiers) == {"url", "message"}
    assert state["models"].supporting == frozenset()
    for kind, payload in [("url", {"url": "https://example.org/account/preferences"}),
                          ("message", {"text": "Please send the one-time code to me immediately."})]:
        path = f"/api/v1/analyze/{kind}"
        baseline = (await client.post(path, json=payload)).json()
        actual = (await live.post(path, json=payload)).json()
        assert actual["assessment"] == baseline["assessment"]
        assert actual["indicators"] == baseline["indicators"]
        assert actual["risk_score"] is None and actual["confidence"] is None
        assert len(actual["models"]) == 1 and actual["models"][0]["status"] == "completed"
        model_check = next(item for item in actual["checks"] if item["name"] == "model_inference")
        assert "ran for evaluation" in model_check["detail"]["en"]


def test_bad_checksum_disables_only_the_affected_model(tmp_path):
    for name in ("registry.json", "url.json", "message.json"):
        (tmp_path / name).write_bytes((ARTIFACTS / name).read_bytes())
    url = tmp_path / "url.json"
    url.write_bytes(url.read_bytes() + b"\n")
    assert set(load_models("shadow", tmp_path).classifiers) == {"message"}
    assert load_models("off", tmp_path).classifiers == {}


def _copy_artifacts(tmp_path):
    for name in ("registry.json", "url.json", "message.json"):
        shutil.copyfile(ARTIFACTS / name, tmp_path / name)
    return json.loads((tmp_path / "registry.json").read_text())


def _write_registry(tmp_path, registry):
    (tmp_path / "registry.json").write_text(json.dumps(registry))


def _approval(digest):
    return {
        "reviewed": True,
        "reviewer": "TrustLens model review",
        "reviewed_at": "2026-12-02",
        "evaluation_sha256": digest,
    }


def _adequate_url_evaluation():
    return {
        "url": {
            "validation_passed": True,
            "same_source_gate_passed": True,
            "later_source_transfer": {
                "samples": 2000, "positives": 500, "recall": 0.95, "precision": 0.95,
            },
            "synthetic_hard_negatives": {"samples": 100, "false_positive_rate": 0.01},
        },
    }


def test_checked_in_registry_never_marks_an_inadequate_artifact_as_supporting():
    registry = json.loads((ARTIFACTS / "registry.json").read_text())
    evaluation = json.loads(DEFAULT_EVALUATION.read_text())
    digest = evaluation_digest()
    for kind, entry in registry.items():
        if entry.get("supporting") is True:
            check = check_promotion(kind, evaluation.get(kind, {}), entry, digest)
            assert check.approved, (kind, check.reasons)


def test_supporting_flag_without_reviewed_approval_is_ignored(tmp_path):
    registry = _copy_artifacts(tmp_path)
    registry["url"]["supporting"] = True
    _write_registry(tmp_path, registry)

    models = load_models("supporting", tmp_path)
    assert "url" in models.classifiers
    assert models.supporting == frozenset()


def test_malformed_approval_metadata_fails_closed(tmp_path):
    registry = _copy_artifacts(tmp_path)
    registry["url"]["supporting"] = True
    registry["url"]["approval"] = "reviewed"
    _write_registry(tmp_path, registry)

    assert load_models("supporting", tmp_path).supporting == frozenset()


def test_missing_evaluation_file_fails_closed(tmp_path):
    registry = _copy_artifacts(tmp_path)
    registry["url"]["supporting"] = True
    registry["url"]["approval"] = _approval("recorded-digest")
    _write_registry(tmp_path, registry)

    missing = tmp_path / "absent-evaluation.json"
    assert load_models("supporting", tmp_path, missing).supporting == frozenset()


def test_ordinary_training_output_cannot_be_promoted():
    entry = training_registry_entry("a" * 64)
    evaluation = _adequate_url_evaluation()["url"]

    check = check_promotion("url", evaluation, entry, "a" * 64)
    assert not check.approved
    assert any("approval" in reason for reason in check.reasons)


def test_reviewed_approval_does_not_override_inadequate_evaluation(tmp_path):
    registry = _copy_artifacts(tmp_path)
    registry["url"]["supporting"] = True
    registry["url"]["approval"] = _approval(evaluation_digest())
    _write_registry(tmp_path, registry)

    assert load_models("supporting", tmp_path).supporting == frozenset()


def test_reviewed_approval_with_adequate_evaluation_promotes_the_artifact(tmp_path):
    registry = _copy_artifacts(tmp_path)
    evaluation_path = tmp_path / "evaluation.json"
    evaluation_path.write_text(json.dumps(_adequate_url_evaluation()))
    registry["url"]["supporting"] = True
    registry["url"]["approval"] = _approval(evaluation_digest(evaluation_path))
    _write_registry(tmp_path, registry)

    models = load_models("supporting", tmp_path, evaluation_path)
    assert models.supporting == frozenset({"url"})


def test_message_promotion_rejects_missing_multilingual_and_out_of_source_evidence():
    entry = {"approval": _approval("recorded-digest")}
    evaluation = {
        "validation_passed": True,
        "same_source_gate_passed": True,
        "test_by_estimated_language": {
            "en": {"samples": 625, "recall": 0.86, "f1": 0.88},
            "unknown": {"samples": 264, "recall": 0.29, "f1": 0.33},
        },
        "synthetic_language_audit": {
            "en": {"model": {"samples": 6, "recall": 0.0}},
            "hi": {"model": {"samples": 6, "recall": 0.0}},
        },
    }

    check = check_promotion("message", evaluation, entry, "recorded-digest")
    assert not check.approved
    assert any("out-of-source" in reason for reason in check.reasons)
    assert any("multilingual" in reason for reason in check.reasons)
    assert any("language audit" in reason for reason in check.reasons)

