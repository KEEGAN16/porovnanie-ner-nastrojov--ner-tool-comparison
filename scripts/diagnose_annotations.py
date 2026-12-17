"""Locate inconsistent AI4Privacy annotations without changing the sample."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from unicodedata import normalize

from inspect_sample import span_issue


SAMPLE = Path(__file__).resolve().parents[1] / "data/processed/sample_en.jsonl"


def compare_value(text, entity):
    """Report exact alternatives, including overlapping occurrences."""
    start, end = entity["start"], entity["end"]
    actual = text[start:end]
    expected = entity.get("value")
    if not isinstance(expected, str) or not expected:
        return "missing or empty value", ""

    offsets = []
    position = text.find(expected)
    while position != -1:
        offsets.append(position)
        position = text.find(expected, position + 1)

    notes = []
    if actual.strip() == expected.strip():
        notes.append("same after trimming")
    if normalize("NFC", actual) == normalize("NFC", expected):
        notes.append("same after NFC normalization")
    if actual.casefold() == expected.casefold():
        notes.append("same after case folding")

    if len(offsets) == 1:
        new_start = offsets[0]
        new_end = new_start + len(expected)
        notes.append(f"found=[{new_start},{new_end})")
        notes.append(f"delta=({new_start - start:+d},{new_end - end:+d})")
        status = "one exact occurrence"
    elif offsets:
        status = "multiple exact occurrences"
        notes.append(f"count={len(offsets)}, first starts={offsets[:5]}")
    else:
        status = "no exact occurrence"
    return status, ", ".join(notes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", nargs="?", type=Path, default=SAMPLE)
    parser.add_argument("--show-values", action="store_true",
                        help="Print annotated and observed values for local review")
    args = parser.parse_args()
    digest = hashlib.sha256()
    outcomes = Counter()
    affected = []
    records = annotations = 0

    with args.sample.open("rb") as stream:
        for line_num, raw in enumerate(stream, 1):
            digest.update(raw)
            try:
                row = json.loads(raw)
                text, mask = row["source_text"], row["privacy_mask"]
                if isinstance(mask, str):
                    mask = json.loads(mask)
                if not isinstance(text, str) or not isinstance(mask, list):
                    raise ValueError("expected text and a list of annotations")
            except (ValueError, KeyError, TypeError) as exc:
                parser.exit(1, f"Invalid record on line {line_num}: {exc}\n")

            records += 1
            annotations += len(mask)
            for number, entity in enumerate(mask, 1):
                issue = span_issue(text, entity)
                if not issue:
                    continue
                if not affected or affected[-1] != line_num:
                    affected.append(line_num)
                    print(f"\nLine {line_num} | text length={len(text)}")
                if issue != "slice differs from annotated value":
                    outcomes[issue] += 1
                    print(f"  #{number} {issue}")
                    continue
                start, end = entity["start"], entity["end"]
                status, notes = compare_value(text, entity)
                outcomes[status] += 1
                print(f"  #{number} {entity['label']} [{start},{end}) | {status}"
                      + (f" | {notes}" if notes else ""))
                if args.show_values:
                    print(f"    expected={ascii(entity.get('value'))} "
                          f"observed={ascii(text[start:end])}")

    if not records:
        parser.exit(1, "Sample is empty\n")
    print(f"\nRecords: {records} | Annotations: {annotations}")
    print(f"Affected records: {len(affected)} | Issues: {sum(outcomes.values())}")
    for status, count in outcomes.items():
        print(f"  {status}: {count}")
    print(f"SHA-256: {digest.hexdigest()}")


if __name__ == "__main__":
    main()
