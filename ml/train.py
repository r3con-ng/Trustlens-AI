"""Train and evaluate compact local models. Run as python -m ml.train."""

import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import tldextract
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from backend.app.engines.message_engine import analyze_message
from backend.app.engines.message_patterns import estimate_language
from backend.app.engines.url_engine import inspect_url
from backend.app.engines.url_parser import InvalidUrl, parse_url
from backend.app.ml.features import (
    FEATURE_SCHEMA,
    TEXT_DIMENSIONS,
    message_features,
    redact_message,
    url_features,
)
from backend.app.ml.models import LinearModel
from backend.app.ml.promotion import training_registry_entry

SEED = 20261201
MIN_PRECISION = 0.88
MAX_FALSE_POSITIVE_RATE = 0.05
MIN_RECALL = 0.20
TRANSFER_URL_SHA256 = "fccce1a99282b3cd8a1fe08fa83350fe44f7afc4c8889a6d0a94ef9c4d7897e3"
HARD_NEGATIVE_URLS = (
    "https://example.org/help/privacy",
    "https://www.example.org/account/preferences",
    "https://cdn.example.org/files/document%20example.pdf",
    "https://login.example.org/account/reset?locale=en",
    "https://jobs.example.org/vacancies?region=delhi&department=support",
    "https://docs.example.org/hi/guides/signing-in",
    "https://www.example.org/?page=2",
    "https://बैंक.example/सहायता",
    "https://a.b.c.d.example.org/status",
    "http://127.0.0.1:5173/",
    "https://[2001:db8::1]:8443/health",
    "http://intranet.example/announcements#today",
)
ARCHIVES = {
    "url": ("phiusiil.zip", "PhiUSIIL_Phishing_URL_Dataset.csv", "0a639fd03aea6308c5b1c10c92aa23c2ce1505447a9137271865cd0badc9a59a"),
    "message": ("smishing.zip", "Dataset_5971.csv", "9bbf3188fdad81495d8e82825648b9b63b53fc86841a3d26c02629990b233cc3"),
}


@dataclass(frozen=True)
class Example:
    value: str
    label: int
    group: str


def verify_checksum(path: Path, checksum: str) -> None:
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != checksum:
            raise ValueError(f"Checksum mismatch for {path.name}")


registered = tldextract.TLDExtract(cache_dir=None, suffix_list_urls=())


def domain_group(hostname: str) -> str:
    return registered(hostname).top_domain_under_public_suffix or hostname


def corpus(kind: str, directory: Path) -> list[Example]:
    filename, member, checksum = ARCHIVES[kind]
    path = directory / filename
    verify_checksum(path, checksum)

    labels: dict[str, set[int]] = defaultdict(set)
    examples: dict[str, Example] = {}
    with ZipFile(path) as archive, TextIOWrapper(archive.open(member), encoding="utf-8-sig", errors="replace", newline="") as source:
        for row in csv.DictReader(source):
            if kind == "url":
                value = row["URL"]
                if len(value) > 2048:
                    continue
                try:
                    url = parse_url(value)
                except InvalidUrl:
                    continue
                label = int(row["label"] == "0")
                group = domain_group(url.hostname)
                key = url.lookup_key
            else:
                value = row["TEXT"]
                label = int(row["LABEL"].casefold() == "smishing")
                key = re.sub(r"[\W_]+", "", redact_message(value))
                if not key:
                    continue
                group = key
            labels[key].add(label)
            examples.setdefault(key, Example(value, label, group))
    return [example for key, example in examples.items() if len(labels[key]) == 1]


def message_groups(examples: list[Example]) -> np.ndarray:
    templates = HashingVectorizer(analyzer="char", ngram_range=(3, 5), alternate_sign=False, n_features=65536)
    features = templates.transform(redact_message(example.value) for example in examples)
    neighbors = NearestNeighbors(n_neighbors=16, metric="cosine", algorithm="brute").fit(features)
    parents = list(range(len(examples)))

    def root(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for start in range(0, len(examples), 128):
        distances, indices = neighbors.kneighbors(features[start:start + 128])
        for row, (distance, neighbor) in enumerate(zip(distances, indices), start=start):
            for index in neighbor[distance <= 0.15]:
                parents[root(int(index))] = root(row)
    return np.array([root(index) for index in range(len(examples))])


def message_matrix(values: list[str]) -> csr_matrix:
    rows, columns, data = [], [], []
    for row, value in enumerate(values):
        for column, weight in message_features(redact_message(value)).items():
            rows.append(row)
            columns.append(column)
            data.append(weight)
    return csr_matrix((data, (rows, columns)), shape=(len(values), TEXT_DIMENSIONS))


def metrics(labels: np.ndarray, predictions: np.ndarray) -> dict:
    tn, fp, fn, tp = map(int, confusion_matrix(labels, predictions, labels=[0, 1]).ravel())
    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    return {
        "samples": len(labels), "positives": tp + fn, "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "precision": round(precision, 4), "recall": round(recall, 4),
        "f1": round(2 * precision * recall / max(precision + recall, 1e-9), 4),
        "false_positive_rate": round(fp / max(1, fp + tn), 4),
        "false_negative_rate": round(fn / max(1, tp + fn), 4),
    }


def passes(result: dict) -> bool:
    return (
        result["precision"] >= MIN_PRECISION and result["false_positive_rate"] <= MAX_FALSE_POSITIVE_RATE
        and result["recall"] >= MIN_RECALL and result["tp"] + result["fp"] >= 20
    )


def choose_threshold(labels: np.ndarray, probabilities: np.ndarray) -> tuple[float, bool]:
    candidates = []
    for threshold in np.arange(0.05, 1, 0.01):
        result = metrics(labels, probabilities >= threshold)
        if passes(result):
            candidates.append((result["recall"], result["precision"], float(threshold)))
    return (round(max(candidates)[2], 2), True) if candidates else (0.95, False)


def calibration(labels: np.ndarray, probabilities: np.ndarray) -> dict:
    error = 0.0
    for index in range(10):
        selected = np.minimum((probabilities * 10).astype(int), 9) == index
        if selected.any():
            error += selected.mean() * abs(labels[selected].mean() - probabilities[selected].mean())
    return {
        "average_precision": round(float(average_precision_score(labels, probabilities)), 4),
        "brier": round(float(brier_score_loss(labels, probabilities)), 4), "ece_10_bins": round(float(error), 4),
    }


def localized_audit(model: LinearModel) -> dict:
    rows = json.loads(Path(__file__).with_name("language-audit.json").read_text(encoding="utf-8"))
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["language"]].append(row)
    return {
        language: {
            "model": metrics(np.array([row["label"] for row in samples]), np.array([
                model.above_threshold(message_features(redact_message(row["text"]))) for row in samples
            ])),
            "rules": metrics(np.array([row["label"] for row in samples]), np.array([
                analyze_message(row["text"]).assessment == "suspicious" for row in samples
            ])),
        }
        for language, samples in grouped.items()
    }


def url_transfer_audit(model: LinearModel, data: Path, seen_domains: set[str]) -> dict:
    path = data / "wangchuk-url.csv"
    verify_checksum(path, TRANSFER_URL_SHA256)
    labels: dict[str, int] = {}
    features: dict[str, tuple[float, ...]] = {}
    overlapping = 0
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            value = row["URL"]
            if len(value) > 2048:
                continue
            try:
                url = parse_url(value)
            except InvalidUrl:
                continue
            if domain_group(url.hostname) in seen_domains:
                overlapping += 1
                continue
            key = url.lookup_key
            label = int(row["Label"])
            if key in labels and labels[key] != label:
                labels[key] = -1
            elif key not in labels:
                labels[key] = label
                features[key] = url_features(url)
    kept = [key for key, label in labels.items() if label >= 0]
    result = metrics(np.array([labels[key] for key in kept]), np.array([
        model.above_threshold(dict(enumerate(features[key]))) for key in kept
    ]))
    return result | {"dataset_sha256": TRANSFER_URL_SHA256, "rows_with_overlapping_domain_excluded": overlapping}


def train(kind: str, data: Path, version: str) -> tuple[LinearModel, dict]:
    examples = corpus(kind, data)
    values = [example.value for example in examples]
    labels = np.array([example.label for example in examples])
    if kind == "url":
        features = np.array([url_features(parse_url(value)) for value in values])
        groups = np.array([example.group for example in examples])
    else:
        features = message_matrix(values)
        groups = message_groups(examples)

    folds = list(StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=SEED).split(features, labels, groups))
    test, validation = folds[0][1], folds[1][1]
    training = np.setdiff1d(folds[0][0], validation)
    partitions = [set(groups[indices]) for indices in (training, validation, test)]
    assert not any(partitions[i] & partitions[j] for i, j in ((0, 1), (0, 2), (1, 2)))

    estimator = LogisticRegression(C=8 if kind == "message" else 1, max_iter=500, random_state=SEED)
    if kind == "url":
        scaler = StandardScaler().fit(features[training])
        estimator.fit(scaler.transform(features[training]), labels[training])
        weights = estimator.coef_[0] / scaler.scale_
        intercept = estimator.intercept_[0] - weights @ scaler.mean_
    else:
        estimator.fit(features[training], labels[training])
        weights, intercept = estimator.coef_[0], estimator.intercept_[0]

    validation_logit = (features[validation] @ weights + intercept).reshape(-1, 1)
    calibrator = LogisticRegression().fit(validation_logit, labels[validation])
    threshold, validation_passed = choose_threshold(labels[validation], calibrator.predict_proba(validation_logit)[:, 1])
    test_logit = (features[test] @ weights + intercept).reshape(-1, 1)
    probabilities = calibrator.predict_proba(test_logit)[:, 1]
    performance = metrics(labels[test], probabilities >= threshold)
    baseline = inspect_url if kind == "url" else analyze_message
    baseline_predictions = np.array([baseline(values[index]).assessment == "suspicious" for index in test])
    model = LinearModel(
        kind=kind, version=version, feature_schema=FEATURE_SCHEMA[kind], threshold=threshold,
        weights=calibrator.coef_[0, 0] * weights, intercept=calibrator.coef_[0, 0] * intercept + calibrator.intercept_[0],
    )
    report = {
        "version": version, "dataset_sha256": ARCHIVES[kind][2], "seed": SEED,
        "groups": {"train": len(partitions[0]), "validation": len(partitions[1]), "test": len(partitions[2])},
        "rows": {"train": len(training), "validation": len(validation), "test": len(test)},
        "test": performance | calibration(labels[test], probabilities),
        "rule_baseline": metrics(labels[test], baseline_predictions), "validation_passed": validation_passed,
        "same_source_gate_passed": bool(validation_passed and passes(performance)),
    }
    if kind == "message":
        estimates = np.array([estimate_language(redact_message(values[index])).primary for index in test])
        report["test_by_estimated_language"] = {
            language: metrics(labels[test][estimates == language], (probabilities >= threshold)[estimates == language])
            for language in sorted(set(estimates))
        }
        report["synthetic_language_audit"] = localized_audit(model)
    else:
        report["later_source_transfer"] = url_transfer_audit(model, data, set(groups))
        predictions = np.array([
            model.above_threshold(dict(enumerate(url_features(parse_url(value))))) for value in HARD_NEGATIVE_URLS
        ])
        report["synthetic_hard_negatives"] = metrics(np.zeros(len(predictions), dtype=int), predictions)
    return model, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--version", default="0.1.0")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    registry, evaluation = {}, {}
    for kind in ARCHIVES:
        model, evaluation[kind] = train(kind, args.data, args.version)
        artifact = model.model_dump_json().encode("utf-8") + b"\n"
        (args.out / f"{kind}.json").write_bytes(artifact)
        # Promotion requires a separate review of deployment-representative data.
        registry[kind] = training_registry_entry(hashlib.sha256(artifact).hexdigest())
        print(f"{kind}: {evaluation[kind]['test']}", flush=True)
    (args.out / "registry.json").write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    (args.out / "evaluation.json").write_text(json.dumps(evaluation, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
