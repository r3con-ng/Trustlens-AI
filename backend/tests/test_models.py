import pytest

from backend.app.ml.models import ARTIFACTS, load_models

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
