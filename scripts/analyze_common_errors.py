"""Diagnose errors for EMAIL and PHONE_NUMBER on the shared evaluation sample."""

import argparse
import hashlib
import json
from collections import Counter

from analyze_presidio_errors import analyze, report_counts
from evaluate_common import LABELS, TOOLS
from evaluate_presidio import REFERENCE_SHA256, read_records
from run_presidio import EXPECTED_SHA256, SAMPLE


def read_texts():
    data = SAMPLE.read_bytes()
    if hashlib.sha256(data).hexdigest() != EXPECTED_SHA256:
        raise SystemExit("Unexpected sample SHA-256. Check sample_en_eval.jsonl.")
    return {i: json.loads(line)["source_text"] for i, line in enumerate(data.splitlines(), 1)}


def read_predictions(tool):
    checksum, mapping = TOOLS[tool]
    records = read_records(f"{tool}_predictions.jsonl", checksum)
    for entities in records.values():
        for item in entities:
            item["label"] = mapping.get(item["label"], item["label"])
    return records


def inspect_text(reference, predictions, texts):
    """Report only counts and positions, keeping source values local."""
    emails = {"ASCII": Counter(), "Non-ASCII": Counter()}
    phones = Counter()
    for record_id, entities in reference.items():
        text = texts[record_id]
        hits = predictions[record_id]
        covered = bytearray(len(text))
        for hit in hits:
            left, right = hit["start"], hit["end"]
            covered[left:right] = bytes([1]) * (right - left)
        exact = Counter((hit["start"], hit["end"], hit["label"]) for hit in hits)
        for entity in entities:
            start, end, label = entity["start"], entity["end"], entity["label"]
            if label == "EMAIL":
                local_part = text[start:end].partition("@")[0]
                group = emails["ASCII" if local_part.isascii() else "Non-ASCII"]
                key = (start, end, label)
                if exact[key]:
                    exact[key] -= 1
                    group["exact"] += 1
                elif any(covered[start:end]):
                    group["overlap"] += 1
                else:
                    group["none"] += 1
            elif label == "PHONE_NUMBER":
                digits = [i for i in range(start, end) if text[i].isdecimal()]
                if not digits:
                    phones["No decimal digits in reference"] += 1
                    print(f"Review PHONE_NUMBER: record {record_id}, [{start},{end})")
                elif all(covered[i] for i in digits):
                    phones["All digits covered"] += 1
                elif any(covered[i] for i in digits):
                    phones["Some digits covered"] += 1
                else:
                    phones["No digits covered"] += 1

    print("\nEMAIL by characters before @ (overlap includes any label after exact matching)")
    for name, group in emails.items():
        print(f"{name}: total={group.total()}, exact={group['exact']}, "
              f"other overlap={group['overlap']}, no overlap={group['none']}")
    report_counts("PHONE_NUMBER digit coverage (all predicted labels)", phones)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=[*TOOLS, "both"], default="scrubadub")
    args = parser.parse_args()
    reference = read_records("reference_en_grouped.jsonl", REFERENCE_SHA256)
    texts = read_texts()
    tools = TOOLS if args.tool == "both" else [args.tool]
    for tool in tools:
        predictions = read_predictions(tool)
        if not reference.keys() == predictions.keys() == texts.keys():
            raise SystemExit(f"Record IDs differ for {tool}.")
        print(f"\n{tool} | Records: {len(reference)}")
        for label in LABELS:
            misses, extras, coverage = analyze(reference, predictions, label)
            print(f"\n{label}")
            report_counts("False negatives", misses)
            report_counts("False positives", extras)
            report_counts("Reference spans by coverage (all predicted labels)", coverage)
        inspect_text(reference, predictions, texts)


if __name__ == "__main__":
    main()
