from time import perf_counter

from ..api.schemas import Check, ModelRun, ScanReport
from ..engines.evidence import signal, text
from ..engines.url_parser import ParsedUrl
from .features import message_features, redact_message, url_features
from .models import MODEL_NAMES, ModelKind, Models


def assess_model(report: ScanReport, models: Models, kind: ModelKind, value: ParsedUrl | str) -> dict | None:
    classifier = models.classifiers.get(kind)
    if classifier is None:
        return None

    started = perf_counter()
    features = (dict(enumerate(url_features(value))) if isinstance(value, ParsedUrl)
                else message_features(redact_message(value)))
    matched = classifier.above_threshold(features)
    telemetry = {
        "name": MODEL_NAMES[kind], "version": classifier.version, "mode": models.mode,
        "signal": matched, "latency_ms": round((perf_counter() - started) * 1000, 3),
    }
    is_supporting = models.mode == "supporting" and kind in models.supporting
    report.models.append(ModelRun(name=MODEL_NAMES[kind], version=classifier.version, status="completed"))
    detail = text(
        f"Ran {MODEL_NAMES[kind]} {classifier.version}. Its signal cannot change the assessment on its own.",
        f"{MODEL_NAMES[kind]} {classifier.version} चलाया गया। इसका संकेत अकेले जाँच का नतीजा नहीं बदल सकता।",
    ) if is_supporting else text(
        f"{MODEL_NAMES[kind]} {classifier.version} ran for evaluation and did not contribute to this assessment.",
        f"{MODEL_NAMES[kind]} {classifier.version} सिर्फ़ परीक्षण के लिए चलाया गया। इससे जाँच का नतीजा नहीं बदला।",
    )
    check = Check(name="model_inference", title=text("Trained model", "प्रशिक्षित मॉडल"), status="completed", detail=detail)
    report.checks = [item for item in report.checks if item.name != check.name] + [check]
    if is_supporting and matched and report.assessment == "suspicious":
        report.indicators.append(signal(
            "model_signal", text("Trained model signal", "प्रशिक्षित मॉडल का संकेत"),
            text("The model found patterns associated with examples labeled as phishing in its training data.",
                 "मॉडल को अपने प्रशिक्षण में फ़िशिंग के तौर पर चिह्नित उदाहरणों जैसे पैटर्न मिले।"),
            source="trustlens_model",
        ))
    return telemetry
