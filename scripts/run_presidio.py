"""Check Presidio on an example or detect entities in the evaluation sample."""

import argparse
import hashlib
import json
import platform
import sys
from collections import Counter
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import NamedTemporaryFile


DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
SAMPLE = DATA / "sample_en_eval.jsonl"
EXPECTED_SHA256 = "b1eedba0697b46538f634772c030b46ba76863cfff4e87914efdf8d264efed55"
OUTPUT = DATA / "presidio_predictions.jsonl"
MODEL = "en_core_web_lg"
THRESHOLD = 0.0


def create_analyzer():
    print(f"Python {platform.python_version()} | {sys.executable}")
    for package in ("presidio-analyzer", "spacy", MODEL):
        try:
            print(f"{package}: {version(package)}")
        except PackageNotFoundError:
            raise SystemExit(f"Missing package: {package}. See the Presidio setup in README.md.")

    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import SpacyNlpEngine

    engine = SpacyNlpEngine(models=[{"lang_code": "en", "model_name": MODEL}])
    return AnalyzerEngine(nlp_engine=engine, supported_languages=["en"])


def detect(analyzer, text):
    results = analyzer.analyze(text=text, language="en", score_threshold=THRESHOLD)
    entities = []
    for result in results:
        if not 0 <= result.start < result.end <= len(text):
            raise ValueError(f"Invalid Presidio span: {result.start}, {result.end}")
        entities.append({
            "start": result.start,
            "end": result.end,
            "label": result.entity_type,
            "score": float(result.score),
        })
    return sorted(entities, key=lambda e: (e["start"], e["end"], e["label"], -e["score"]))


def check_installation(analyzer):
    labels = sorted(analyzer.get_supported_entities(language="en"))
    print(f"Supported English labels ({len(labels)}): {', '.join(labels)}")
    text = "Jane Smith works in London. Her email is jane.smith@example.com"
    print(f"Example: {text}")
    found_email = False
    for entity in detect(analyzer, text):
        start, end = entity["start"], entity["end"]
        value = text[start:end]
        print(f"{entity['label']} [{start},{end}) {value!r} score={entity['score']:.3f}")
        if entity["label"] == "EMAIL_ADDRESS" and value == "jane.smith@example.com":
            found_email = True
    if not found_email:
        raise SystemExit("Check failed: expected an exact EMAIL_ADDRESS span.")
    print("Presidio check: OK")


def count_urls_in_emails(entities):
    """Count each URL prediction once if it lies within a predicted email."""
    emails = [e for e in entities if e["label"] in {"EMAIL", "EMAIL_ADDRESS"}]
    return sum(
        any(email["start"] <= url["start"] and url["end"] <= email["end"]
            for email in emails)
        for url in entities if url["label"] == "URL"
    )


def run_sample(analyzer):
    raw = SAMPLE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED_SHA256:
        raise SystemExit("Unexpected sample SHA-256. Check sample_en_eval.jsonl.")
    rows = raw.splitlines()
    counts = Counter()
    empty = 0
    urls_in_emails = 0
    records_with_nested_urls = 0
    digest = hashlib.sha256()
    temp = NamedTemporaryFile(dir=OUTPUT.parent, delete=False)
    temp_path = Path(temp.name)
    try:
        with temp:
            for record_id, line in enumerate(rows, 1):
                text = json.loads(line)["source_text"]
                entities = detect(analyzer, text)
                counts.update(entity["label"] for entity in entities)
                nested_urls = count_urls_in_emails(entities)
                urls_in_emails += nested_urls
                if nested_urls:
                    records_with_nested_urls += 1
                if not entities:
                    empty += 1
                prediction = {"record_id": record_id, "entities": entities}
                payload = (json.dumps(prediction, allow_nan=False) + "\n").encode("utf-8")
                temp.write(payload)
                digest.update(payload)
                if record_id % 100 == 0:
                    print(f"Processed: {record_id}/{len(rows)}", flush=True)
        temp_path.replace(OUTPUT)
    finally:
        temp_path.unlink(missing_ok=True)

    print(f"Records: {len(rows)} | Without predictions: {empty}")
    print(f"Predicted spans: {counts.total()} | Labels: {len(counts)}")
    for label, count in counts.most_common():
        print(f"{label:<24} {count:>6}")
    print(f"URL predictions within predicted emails: {urls_in_emails} of {counts['URL']}")
    print(f"Records with such URLs: {records_with_nested_urls} of {len(rows)}")
    print(f"Output: {OUTPUT.name}")
    print(f"Predictions SHA-256: {digest.hexdigest()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true", help="Run the full evaluation sample")
    args = parser.parse_args()
    analyzer = create_analyzer()
    if args.sample:
        run_sample(analyzer)
    else:
        check_installation(analyzer)


if __name__ == "__main__":
    main()
