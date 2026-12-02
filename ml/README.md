# TrustLens URL and SMS model card

Both bundled classifiers are version **0.1.0**, trained locally with logistic regression and validation-set calibration. They run in **shadow mode**: the server records whether the internal threshold was crossed, with no submitted text or URL in the log. The output does not add a finding or change an assessment. Reports do not show a model probability, confidence, or risk score.

## Dataset manifest

| Source (CC BY 4.0) | Role and labels | Local training filename |
| --- | --- | --- |
| Arvind Prasad and Shalini Chandra, [PhiUSIIL Phishing URL (Website)](https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+website), UCI, 2024 | URL training, validation and held-out test. Only `URL` and `label` are read; source label `0` is phishing and `1` is legitimate. | `phiusiil.zip`, with `PhiUSIIL_Phishing_URL_Dataset.csv` inside |
| Sandhya Mishra and Devpriya Soni, [SMS Phishing Dataset for Machine Learning and Pattern Recognition](https://doi.org/10.17632/f45bkkt8pr.1), Mendeley v1, 2022 | SMS training, validation and held-out test. `smishing` is positive; `ham` and `spam` are non-smishing examples. This is a smishing label, so a negative does not imply a harmless message. | [Dataset_5971.zip](https://data.mendeley.com/public-files/datasets/f45bkkt8pr/files/edb361de-918d-469f-9106-e84823830665/file_downloaded), saved as `smishing.zip` |
| Tandin Wangchuk, [Phishing URL dataset](https://doi.org/10.17632/3jddhy2f6s.1), Mendeley v1, 2026 | URL transfer test only. Source label `1` is phishing and `0` is legitimate. | [dataset2.csv](https://data.mendeley.com/public-files/datasets/3jddhy2f6s/files/575f34ca-98c8-42cd-affe-7dad6aaf17a2/file_downloaded), saved as `wangchuk-url.csv` |

The three inputs are SHA-256 pinned in [`train.py`](train.py). No raw dataset is included in the application. [`language-audit.json`](language-audit.json) contains synthetic message examples labelled by intended tactic and language. The URL hard negatives are synthetic addresses using reserved domains or documentation addresses. Training does not visit any linked site or fetch webpage features.

## Training and splits

- **URL:** Skip unsupported or oversized addresses. Deduplicate by normalized URL and remove conflicting labels. Group by registrable domain using the bundled Public Suffix List. Use 21 locally computed structural features such as length, path depth, and address syntax, without source-supplied webpage or reputation features.
- **SMS:** Normalize text, replace recognized URLs, email addresses and numbers, then cap at 1,500 characters. Remove duplicates and conflicting labels. Keep near-duplicate templates together via character n-gram cosine similarity. The classifier uses hashed 3–5-character features; text and vocabulary are absent from the artifact.
- **Both:** [Training code](train.py) uses stratified group folds with seed `20261201`. It checks that no computed groups overlap across the train, validation and test partitions. A sigmoid is fitted on validation scores; that partition also selects the threshold. The development criteria were at least 88% precision, no more than 5% false positives, at least 20% recall, and at least 20 predicted positives. The resulting thresholds are 0.08 for URL and 0.55 for SMS. Neither threshold is approved for user-facing evidence.

## Held-out results

| Model | Train / validation / test rows | Precision | Recall | False-positive rate | Average precision | Brier score | ECE (10 bins) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| URL | 167,628 / 33,526 / 33,527 | 99.25% | 99.59% | 0.56% | 0.9988 | 0.0023 | 0.0005 |
| SMS | 3,977 / 795 / 889 | 89.31% | 82.98% | 1.87% | 0.9522 | 0.0291 | 0.0128 |

[`evaluation.json`](evaluation.json) records confusion matrices, the standalone rules baseline, and the additional audits. The same-source results do not generalize to the intended traffic:

- **URL:** On the later-published dataset, after excluding every domain seen in the first corpus, 61,092 rows remained. Precision fell to 17.15%, with a **99.71% false-positive rate**. All 12 synthetic hard negatives were also flagged. Publication dates alone do not establish when each URL was observed. Domain grouping does not rule out campaigns that span unrelated domains.
- **SMS:** The held-out data has 625 messages estimated as English (85.82% recall) and 264 as unknown (2 of 7 positives identified). It offers no measured coverage for Hindi or Hinglish. The SMS model missed **all 11 positives** across 22 synthetic English, Hindi, Hinglish and mixed examples. The language estimate and template grouping are heuristic; the small synthetic audit is not a population estimate.

On one local Linux CPython 3.12 smoke run the two artifacts plus registry totaled about 80 KiB. The batch of 1,000 repeated calls per model gave p95 feature extraction plus inference of about 0.02 ms for the URL input and 0.30 ms for the mixed-language SMS input. These are local measurements on fixed inputs, separate from hosted cold-start and request latency.

## Reproduce the run

From the TrustLens 2.0 directory, save the three files under `.cache/ml/data/` with the names above. The reference training environment was CPython 3.14.10 on Linux with the packages in [`requirements.txt`](requirements.txt).

```sh
mkdir -p .cache/tmp .cache/ml/data
export TMPDIR="$PWD/.cache/tmp" UV_CACHE_DIR="$PWD/.cache/uv"
uv venv --python 3.14.10 .cache/venv-training
uv pip install --python .cache/venv-training/bin/python -r ml/requirements.txt
.cache/venv-training/bin/python -m ml.train --data .cache/ml/data --out .cache/ml/reproduction --version 0.1.0
diff -u ml/evaluation.json .cache/ml/reproduction/evaluation.json
```

The output directory contains `url.json`, `message.json`, `registry.json`, and `evaluation.json`. A rerun reproduced `evaluation.json` exactly and matched the thresholds; the largest coefficient or intercept difference was under `1.4e-10`. Compare results with [`backend/app/ml/artifacts/`](../backend/app/ml/artifacts/) before packaging. Numerical libraries can produce slightly different weights and therefore different byte hashes even when evaluation agrees. Each registry records the exact file hashes of its own artifacts.

## Promotion and rollback

Both registry entries explicitly disallow supporting evidence. Ordinary training writes only a checksum and `supporting: false` through `training_registry_entry`, with no approval fields, so a training run cannot promote its own output. The runtime loader refuses `supporting: true` unless the registry entry also contains an explicit reviewed approval (`reviewed`, `reviewer`, `reviewed_at`, and the SHA-256 of `evaluation.json`) and that evaluation passes the out-of-source, hard-negative, and multilingual gates in [`backend/app/ml/promotion.py`](../backend/app/ml/promotion.py). The backend suite runs the same gate against the checked-in registry, so flipping the flag without adequate results fails CI. Do not add approval metadata until the review is complete.

Before promotion, evaluate a new version on timestamped, later-collected samples with held-out campaigns and benign hard negatives (deep links, account workflows and internationalized domains), plus consented and independently labelled Hindi, English, Hinglish and mixed messages. Keep provenance, licence, label rationale, date and campaign group with new examples; use an uncertain label for disputed cases and exclude those from binary evaluation. Review privacy and duplicates before adding examples. Feedback about a redacted report is queued for review and is never automatically used as a training label.

Ship a reviewed candidate to a preview in shadow mode before considering supporting evidence. Watch version and timing logs, language breakdown, reviewed false positives and false negatives, and provider failures. `TRUSTLENS_MODELS=off` plus a restart or redeploy disables inference. The versioned artifacts and registry must travel together; missing, incompatible or checksum-mismatched artifacts disable only the affected model.
