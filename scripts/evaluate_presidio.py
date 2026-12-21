"""Score directly comparable Presidio labels and inspect selected overlaps."""

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
REFERENCE_SHA256 = "e7e9e4465ddf2706b8bbbe207f20f6ab67f3a168fb62d52dc994bce9064b4e9f"
PREDICTIONS_SHA256 = "885a3df18b99097f1934b92e2c7140a93f171dd5c9e2ce926bb5f515a33f55fa"
LABELS = ("PERSON", "EMAIL", "PHONE_NUMBER", "IP_ADDRESS")
PREDICTION_MAP = {"EMAIL_ADDRESS": "EMAIL"}


def read_records(filename, expected_hash):
    raw = (DATA / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_hash:
        raise SystemExit(f"Unexpected SHA-256 for {filename}. Check the run against README.md.")
    records = {}
    for line in raw.splitlines():
        row = json.loads(line)
        record_id = row["record_id"]
        if record_id in records:
            raise SystemExit(f"Duplicate record {record_id} in {filename}")
        records[record_id] = row["entities"]
    return records


def collect_spans(records, mapping):
    spans = defaultdict(Counter)
    for record_id, entities in records.items():
        for entity in entities:
            label = mapping.get(entity["label"], entity["label"])
            spans[label][record_id, entity["start"], entity["end"]] += 1
    return spans


def percentage(numerator, denominator):
    return f"{100 * numerator / denominator:.2f}%" if denominator else "n/a"


def show_scores(gold, predicted):
    print("Exact matches on four labels only")
    print(f"{'Label':<15} {'Gold':>5} {'Pred':>5} {'TP':>5} {'FP':>5} {'FN':>5}"
          f" {'Precision':>10} {'Recall':>9} {'F1':>9}")
    total_gold = total_predicted = total_tp = 0
    for label in LABELS:
        expected = gold[label].total()
        found = predicted[label].total()
        tp = (gold[label] & predicted[label]).total()
        print_scores(label, expected, found, tp)
        total_gold += expected
        total_predicted += found
        total_tp += tp
    print_scores("Micro (4)", total_gold, total_predicted, total_tp)


def print_scores(label, expected, found, tp):
    precision = percentage(tp, found)
    recall = percentage(tp, expected)
    f1 = percentage(2 * tp, expected + found)
    print(f"{label:<15} {expected:>5} {found:>5} {tp:>5} {found - tp:>5} {expected - tp:>5}"
          f" {precision:>10} {recall:>9} {f1:>9}")


def show_diagnostics(reference, predictions):
    empty_records = records_with_predictions = 0
    urls = contained = 0
    license_matches = Counter()
    for record_id, entities in reference.items():
        results = predictions[record_id]
        if not entities:
            empty_records += 1
            if results:
                records_with_predictions += 1

        labels_at = defaultdict(set)
        emails = []
        for entity in entities:
            start, end = entity["start"], entity["end"]
            labels_at[start, end].add(entity["label"])
            if entity["label"] == "EMAIL":
                emails.append((start, end))

        for result in results:
            start, end = result["start"], result["end"]
            if result["label"] == "URL":
                urls += 1
                if any(left <= start and end <= right for left, right in emails):
                    contained += 1
            elif result["label"] == "US_DRIVER_LICENSE":
                matches = labels_at.get((start, end), set())
                key = " + ".join(sorted(matches)) if matches else "(no exact span)"
                license_matches[key] += 1

    print("\nDiagnostics across all labels")
    print(f"Unannotated records with predictions: {records_with_predictions}/{empty_records}")
    print(f"URLs within reference EMAIL: {contained}/{urls} ({percentage(contained, urls)})")
    print("US_DRIVER_LICENSE predictions by reference label at identical boundaries:")
    for label, count in license_matches.most_common():
        print(f"  {label:<25} {count:>5}")


def main():
    reference = read_records("reference_en_grouped.jsonl", REFERENCE_SHA256)
    predictions = read_records("presidio_predictions.jsonl", PREDICTIONS_SHA256)
    if reference.keys() != predictions.keys():
        raise SystemExit("Record IDs differ between the reference and predictions.")
    print(f"Records: {len(reference)}")
    show_scores(collect_spans(reference, {}), collect_spans(predictions, PREDICTION_MAP))
    show_diagnostics(reference, predictions)


if __name__ == "__main__":
    main()
