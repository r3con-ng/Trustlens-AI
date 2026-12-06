import hashlib
import json
import logging
from dataclasses import dataclass, field
from math import log
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from .features import FEATURE_SCHEMA, TEXT_DIMENSIONS, URL_FEATURES
from .promotion import DEFAULT_EVALUATION, check_promotion, evaluation_digest

ARTIFACTS = Path(__file__).with_name("artifacts")
ModelKind = Literal["url", "message"]
ModelMode = Literal["off", "shadow", "supporting"]
MODEL_NAMES: dict[ModelKind, str] = {"url": "TrustLens URL", "message": "TrustLens SMS"}
logger = logging.getLogger(__name__)


class LinearModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: ModelKind
    version: Annotated[str, Field(pattern=r"^\d+\.\d+\.\d+$", max_length=20)]
    feature_schema: str
    weights: tuple[FiniteFloat, ...]
    intercept: FiniteFloat
    threshold: Annotated[float, Field(gt=0, lt=1)]

    def above_threshold(self, features: dict[int, float]) -> bool:
        logit = self.intercept + sum(self.weights[index] * value for index, value in features.items())
        return logit >= log(self.threshold / (1 - self.threshold))


@dataclass(frozen=True)
class Models:
    mode: ModelMode = "off"
    classifiers: dict[ModelKind, LinearModel] = field(default_factory=dict)
    supporting: frozenset[ModelKind] = field(default_factory=frozenset)


def load_models(
    mode: str,
    path: Path = ARTIFACTS,
    evaluation_path: Path = DEFAULT_EVALUATION,
) -> Models:
    if mode == "off":
        return Models()
    if mode not in {"shadow", "supporting"}:
        logger.warning("Invalid TRUSTLENS_MODELS setting; models disabled.")
        return Models()
    try:
        registry = json.loads((path / "registry.json").read_bytes())
    except (OSError, ValueError):
        logger.warning("Could not load the TrustLens model registry.")
        return Models(mode=mode)

    evaluation: dict | None = None
    digest: str | None = None
    if mode == "supporting":
        try:
            evaluation = json.loads(evaluation_path.read_bytes())
            digest = evaluation_digest(evaluation_path)
            if not isinstance(evaluation, dict):
                raise TypeError("Evaluation must be an object")
        except (OSError, TypeError, ValueError):
            logger.warning("Could not load the model evaluation; no artifact can be promoted.")
            evaluation = digest = None

    classifiers: dict[ModelKind, LinearModel] = {}
    supporting: set[ModelKind] = set()
    dimensions: dict[ModelKind, int] = {"url": len(URL_FEATURES), "message": TEXT_DIMENSIONS}
    for kind, dimension in dimensions.items():
        try:
            with (path / f"{kind}.json").open("rb") as source:
                raw = source.read(128 * 1024 + 1)
            if len(raw) > 128 * 1024 or hashlib.sha256(raw).hexdigest() != registry[kind]["sha256"]:
                raise ValueError("Invalid model checksum or size")
            model = LinearModel.model_validate_json(raw)
            if model.kind != kind or model.feature_schema != FEATURE_SCHEMA[kind] or len(model.weights) != dimension:
                raise ValueError("Incompatible feature schema")
            classifiers[kind] = model
            if registry[kind].get("supporting") is True:
                if evaluation is None or digest is None:
                    logger.warning(
                        "Model %s is marked supporting but has no reviewed evaluation.", kind,
                    )
                else:
                    check = check_promotion(kind, evaluation.get(kind, {}), registry[kind], digest)
                    if check.approved:
                        supporting.add(kind)
                    else:
                        logger.warning(
                            "Model %s is marked supporting but failed promotion: %s",
                            kind, "; ".join(check.reasons),
                        )
        except (OSError, ValueError, TypeError, KeyError):
            logger.warning("Could not load the TrustLens %s model.", kind)
    return Models(mode=mode, classifiers=classifiers, supporting=frozenset(supporting))
