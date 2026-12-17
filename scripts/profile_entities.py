"""Verify the evaluation sample and profile entity labels and name boundaries."""

import hashlib
import json
from collections import Counter
from itertools import pairwise
from pathlib import Path

from inspect_sample import span_issue


SAMPLE = Path(__file__).resolve().parents[1] / "data/processed/sample_en_eval.jsonl"
EXPECTED_SHA256 = "b1eedba0697b46538f634772c030b46ba76863cfff4e87914efdf8d264efed55"


def separator(text, left, right):
    if right["start"] < left["end"]:
        return "overlap"
    gap = text[left["end"]:right["start"]]
    if not gap:
        return "no gap"
    if gap == " ":
        return "single space"
    if gap.isspace():
        return "other whitespace"
    if gap.strip() in {"-", ",", "'"}:
        return f"punctuation {gap.strip()!r}"
    return "other text or punctuation"


def main():
    mentions = Counter()
    documents = Counter()
    name_pairs = Counter()
    digest = hashlib.sha256()
    records = empty = invalid = 0
    with SAMPLE.open("rb") as stream:
        for records, raw in enumerate(stream, start=1):
            digest.update(raw)
            row = json.loads(raw)
            text = row["source_text"]
            mask = row["privacy_mask"]
            if isinstance(mask, str):
                mask = json.loads(mask)
            if not isinstance(text, str) or not isinstance(mask, list):
                raise SystemExit(f"Unexpected record format on line {records}")
            if not mask:
                empty += 1
            issues = sum(span_issue(text, entity) is not None for entity in mask)
            if issues:
                invalid += issues
                print(f"Line {records}: {issues} invalid annotations")
                continue

            labels = [entity["label"] for entity in mask]
            mentions.update(labels)
            documents.update(set(labels))
            ordered = sorted(mask, key=lambda item: (item["start"], item["end"]))
            for left, right in pairwise(ordered):
                if all(item["label"].startswith(("GIVENNAME", "LASTNAME"))
                       for item in (left, right)):
                    key = (left["label"], right["label"], separator(text, left, right))
                    name_pairs[key] += 1

    print(f"Evaluation SHA-256: {digest.hexdigest()}")
    print(f"Records: {records} | Without annotations: {empty}")
    print(f"Invalid annotations: {invalid}")
    if digest.hexdigest() != EXPECTED_SHA256:
        raise SystemExit("Unexpected sample checksum. Compare with the evaluation hash in README.md.")
    if invalid:
        raise SystemExit("Review invalid annotations before mapping labels.")
    print(f"Annotations: {mentions.total()} | Labels: {len(mentions)}")
    print(f"\n{'Label':<20} {'Mentions':>9} {'Records':>9}")
    for label, count in mentions.most_common():
        print(f"{label:<20} {count:>9} {documents[label]:>9}")
    print("\nConsecutive name annotations in text order:")
    for (first, second, gap), count in name_pairs.most_common():
        print(f"{first} -> {second} | {gap}: {count}")


if __name__ == "__main__":
    main()
