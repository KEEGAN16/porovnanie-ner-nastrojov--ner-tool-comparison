"""Map reference labels without changing spans and preview candidate name joins."""

import hashlib
import json
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

from inspect_sample import span_issue
from profile_entities import EXPECTED_SHA256, SAMPLE


LABEL_MAP = {
    "GIVENNAME1": "PERSON",
    "GIVENNAME2": "PERSON",
    "LASTNAME1": "PERSON",
    "LASTNAME2": "PERSON",
    "LASTNAME3": "PERSON",
    "TEL": "PHONE_NUMBER",
    "IP": "IP_ADDRESS",
}

# These transitions are used for diagnostics only.
NAME_TRANSITIONS = {
    ("GIVENNAME1", "GIVENNAME2"),
    ("GIVENNAME1", "LASTNAME1"),
    ("GIVENNAME2", "LASTNAME1"),
    ("LASTNAME1", "LASTNAME2"),
    ("LASTNAME2", "LASTNAME3"),
}


def map_record(raw, record_id):
    row = json.loads(raw)
    text = row["source_text"]
    mask = row["privacy_mask"]
    if isinstance(mask, str):
        mask = json.loads(mask)
    if not isinstance(text, str) or not isinstance(mask, list):
        raise ValueError(f"Unexpected record format on line {record_id}")

    entities = []
    for index, item in enumerate(mask, 1):
        issue = span_issue(text, item)
        if issue:
            raise ValueError(f"Line {record_id}, annotation {index}: {issue}")
        original = item["label"]
        entities.append({
            "start": item["start"],
            "end": item["end"],
            "label": LABEL_MAP.get(original, original),
            "source_label": original,
        })
    entities.sort(key=lambda entity: (entity["start"], entity["end"]))
    return text, entities


def name_chains(text, entities):
    """Yield the length of each maximal chain, including single parts."""
    previous = None
    length = 0
    for entity in entities:
        if entity["label"] != "PERSON":
            if length:
                yield length
            previous = None
            length = 0
            continue

        if previous is not None:
            transition = previous["source_label"], entity["source_label"]
            gap = text[previous["end"]:entity["start"]]
            if transition not in NAME_TRANSITIONS or gap not in {" ", "-"}:
                yield length
                length = 0
        length += 1
        previous = entity
    if length:
        yield length


def main():
    output = Path(SAMPLE).with_name("reference_en.jsonl")
    source_hash = hashlib.sha256()
    output_hash = hashlib.sha256()
    counts = Counter()
    lengths = Counter()
    records = empty = 0
    temp_path = None
    try:
        with SAMPLE.open("rb") as source, NamedTemporaryFile(
            dir=output.parent, delete=False
        ) as target:
            temp_path = Path(target.name)
            for records, raw in enumerate(source, 1):
                source_hash.update(raw)
                text, entities = map_record(raw, records)
                if not entities:
                    empty += 1
                counts.update(entity["label"] for entity in entities)
                lengths.update(name_chains(text, entities))
                row = {"record_id": records, "entities": entities}
                line = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
                target.write(line)
                output_hash.update(line)

        if source_hash.hexdigest() != EXPECTED_SHA256:
            raise SystemExit("Unexpected evaluation sample SHA-256. Check sample_en_eval.jsonl.")
        temp_path.replace(output)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

    print(f"Records: {records} | Without annotations: {empty}")
    print(f"Reference spans: {counts.total()} | Labels: {len(counts)}")
    for label, count in counts.most_common():
        print(f"{label:<20} {count:>6}")
    print(f"Output: {output.name}")
    print(f"Reference SHA-256: {output_hash.hexdigest()}")
    print("\nName grouping preview only (no spans merged in the file):")
    for length, count in sorted(lengths.items()):
        print(f"Chains of {length} part(s): {count}")
    print(f"Candidate multi-part names: {lengths.total() - lengths[1]}")
    print(f"PERSON spans after proposed joins: {lengths.total()}")
    print(f"All spans after proposed joins: {counts.total() - counts['PERSON'] + lengths.total()}")


if __name__ == "__main__":
    main()
