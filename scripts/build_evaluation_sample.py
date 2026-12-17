"""Keep complete records that pass the annotation checks in inspect_sample."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from inspect_sample import span_issue


DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
SOURCE = DATA / "sample_en.jsonl"
OUTPUT = DATA / "sample_en_eval.jsonl"


def read_record(raw, line_number):
    try:
        record = json.loads(raw)
        text = record["source_text"]
        mask = record["privacy_mask"]
        if isinstance(mask, str):
            mask = json.loads(mask)
        if not isinstance(text, str) or not isinstance(mask, list):
            raise ValueError("expected text and a list of annotations")
        return text, mask
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError(f"Invalid record on line {line_number}: {error}") from error


def main():
    source_hash = hashlib.sha256()
    output_hash = hashlib.sha256()
    records = retained = unannotated = 0
    kept_annotations = mismatches = other_excluded = 0
    temp_path = None
    try:
        with SOURCE.open("rb") as source, NamedTemporaryFile(
            dir=OUTPUT.parent, delete=False
        ) as target:
            temp_path = Path(target.name)
            for records, raw in enumerate(source, start=1):
                source_hash.update(raw)
                text, mask = read_record(raw, records)
                issues = sum(span_issue(text, item) is not None for item in mask)
                if issues:
                    mismatches += issues
                    other_excluded += len(mask) - issues
                    print(f"Excluded line {records}: {issues} of {len(mask)} failed")
                    continue
                target.write(raw)
                output_hash.update(raw)
                retained += 1
                kept_annotations += len(mask)
                if not mask:
                    unannotated += 1

        if not retained:
            raise ValueError("No eligible records. Check the source sample.")
        temp_path.replace(OUTPUT)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

    print(f"Source SHA-256: {source_hash.hexdigest()}")
    print(f"Source records: {records}")
    print(f"Excluded records: {records - retained}")
    print(f"Failed annotations: {mismatches}")
    print(f"Other annotations in excluded records: {other_excluded}")
    print(f"Evaluation records: {retained}")
    print(f"Records without annotations: {unannotated}")
    print(f"Evaluation annotations: {kept_annotations}")
    print(f"Output: {OUTPUT.name}")
    print(f"Evaluation SHA-256: {output_hash.hexdigest()}")


if __name__ == "__main__":
    main()
