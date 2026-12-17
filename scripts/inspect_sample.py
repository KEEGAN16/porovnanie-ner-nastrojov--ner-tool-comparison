"""Summarize AI4Privacy gold annotations and check their character offsets."""

import argparse
import json
from collections import Counter
from pathlib import Path


def span_issue(text, entity):
    if not isinstance(entity, dict):
        return "annotation is not an object"
    label = entity.get("label")
    if not isinstance(label, str) or not label.strip():
        return "missing label"
    start, end = entity.get("start"), entity.get("end")
    if type(start) is not int or type(end) is not int:
        return "offsets are not integers"
    if not 0 <= start < end <= len(text):
        return "offsets outside text or empty span"
    if text[start:end] != entity.get("value"):
        return "slice differs from annotated value"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", nargs="?", type=Path,
                        default=Path("data/processed/sample_en.jsonl"))
    path = parser.parse_args().sample
    mentions = Counter()
    documents = Counter()
    problems = Counter()
    examples = []
    records = annotations = empty = 0

    with path.open(encoding="utf-8") as stream:
        for line_num, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
                text, mask = row["source_text"], row["privacy_mask"]
                if isinstance(mask, str):
                    mask = json.loads(mask)
                if not isinstance(text, str) or not isinstance(mask, list):
                    raise ValueError("expected text and a list of annotations")
            except (ValueError, KeyError, TypeError) as exc:
                parser.exit(1, f"Invalid record on line {line_num}: {exc}\n")

            records += 1
            if not mask:
                empty += 1
            labels = set()
            for position, entity in enumerate(mask, 1):
                annotations += 1
                issue = span_issue(text, entity)
                if issue:
                    problems[issue] += 1
                    if len(examples) < 10:
                        examples.append(f"line {line_num}, annotation {position}: {issue}")
                    continue
                label = entity["label"]
                mentions[label] += 1
                labels.add(label)
            documents.update(labels)

    print(f"Records: {records}\nRecords without annotations: {empty}")
    print(f"Annotations: {annotations}\nInvalid annotations: {sum(problems.values())}")
    print("\nLabel                 Valid mentions   Records with label")
    for label, count in mentions.most_common():
        print(f"{label:<24} {count:>8} {documents[label]:>20}")
    for issue, count in problems.items():
        print(f"{issue}: {count}")
    for example in examples:
        print(example)
    if not records:
        parser.exit(1, "Sample is empty\n")
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
