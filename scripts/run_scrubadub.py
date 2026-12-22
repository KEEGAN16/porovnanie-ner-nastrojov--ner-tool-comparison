"""Check the default English scrubadub detectors or run the evaluation sample."""

import argparse
import hashlib
import json
import platform
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile

import scrubadub


DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
SAMPLE = DATA / "sample_en_eval.jsonl"
EXPECTED_SHA256 = "b1eedba0697b46538f634772c030b46ba76863cfff4e87914efdf8d264efed55"
OUTPUT = DATA / "scrubadub_predictions.jsonl"
LOCALE = "en_US"


def detect(scrubber, text):
    entities = []
    for finding in scrubber.iter_filth(text, run_post_processors=False):
        # The scrubber combines overlapping detector hits for text replacement.
        # Keep each original label and span for the detection experiment.
        for part in getattr(finding, "filths", [finding]):
            start, end = part.beg, part.end
            if not 0 <= start < end <= len(text) or text[start:end] != part.text:
                raise ValueError(f"Invalid {part.type} span [{start},{end})")
            entities.append({"start": start, "end": end, "label": part.type})
    return sorted(entities, key=lambda e: (e["start"], e["end"], e["label"]))


def check_installation(scrubber):
    text = "Jane Smith works in London. Call +1 202-555-0143 or email jane.smith@example.com"
    expected = {("phone", "+1 202-555-0143"), ("email", "jane.smith@example.com")}
    print(f"Example: {text}")
    for item in detect(scrubber, text):
        start, end = item["start"], item["end"]
        value = text[start:end]
        print(f"{item['label']} [{start},{end}) {value!r}")
        expected.discard((item["label"], value))
    if expected:
        raise SystemExit(f"Missing exact example detections: {sorted(expected)}")
    print(f"Cleaned example: {scrubber.clean(text)}")
    print("scrubadub check: OK")


def run_sample(scrubber):
    raw = SAMPLE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED_SHA256:
        raise SystemExit("Unexpected sample SHA-256. Check sample_en_eval.jsonl.")
    rows = raw.splitlines()
    counts = Counter()
    empty = 0
    digest = hashlib.sha256()
    temp = NamedTemporaryFile(dir=OUTPUT.parent, delete=False)
    temp_path = Path(temp.name)
    try:
        with temp:
            for record_id, line in enumerate(rows, 1):
                text = json.loads(line)["source_text"]
                entities = detect(scrubber, text)
                counts.update(item["label"] for item in entities)
                if not entities:
                    empty += 1
                row = {"record_id": record_id, "tool": "scrubadub", "entities": entities}
                payload = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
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
    print(f"Output: {OUTPUT.name}")
    print(f"Predictions SHA-256: {digest.hexdigest()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true", help="Run the full evaluation sample")
    args = parser.parse_args()
    print(f"Python {platform.python_version()} | Locale: {LOCALE}")
    for package in ("scrubadub", "phonenumbers", "python-stdnum", "textblob"):
        print(f"{package}: {version(package)}")
    scrubber = scrubadub.Scrubber(locale=LOCALE)
    print("Active detectors:", ", ".join(sorted(scrubber._detectors)))
    if args.sample:
        run_sample(scrubber)
    else:
        check_installation(scrubber)


if __name__ == "__main__":
    main()
