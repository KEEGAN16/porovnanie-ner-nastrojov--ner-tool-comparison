"""Diagnose strict matching errors and potential masking coverage for two labels."""

from collections import Counter

from evaluate_presidio import (
    PREDICTION_MAP,
    PREDICTIONS_SHA256,
    REFERENCE_SHA256,
    percentage,
    read_records,
)


def spans(entities, mapping):
    return Counter(
        (entity["start"], entity["end"], mapping.get(entity["label"], entity["label"]))
        for entity in entities
    )


def error_type(span, opposite):
    """Classify an unmatched occurrence against all spans on the other side."""
    if span in opposite:
        return "Extra copy of an exact match"
    start, end, label = span
    exact_labels = sorted(other for a, b, other in opposite if a == start and b == end)
    if exact_labels:
        return "Same boundaries, other label: " + " + ".join(exact_labels)
    overlaps = {other for a, b, other in opposite if a < end and start < b}
    if label in overlaps:
        return "Different boundaries, same label overlaps"
    if overlaps:
        return "Different boundaries, only other labels overlap"
    return "No overlap"


def coverage(span, ordered_predictions):
    """Count covered characters once, even for nested or overlapping predictions."""
    start, end, _ = span
    cursor = start
    covered = 0
    for left, right, _ in ordered_predictions:
        if left >= end:
            break
        if right <= cursor:
            continue
        covered += min(right, end) - max(left, cursor)
        cursor = min(right, end)
    if covered == end - start:
        return "Full"
    return "Partial" if covered else "None"


def report_counts(title, counts):
    total = counts.total()
    print(f"{title}: {total}")
    for reason, count in counts.most_common():
        print(f"  {reason:<55} {count:>4}  {percentage(count, total):>7}")


def analyze(reference, predictions, label):
    misses = Counter()
    extras = Counter()
    coverage_counts = Counter()
    for record_id, entities in reference.items():
        gold = spans(entities, {})
        predicted = spans(predictions[record_id], PREDICTION_MAP)
        ordered = sorted(predicted)
        for span, count in gold.items():
            if span[2] == label:
                coverage_counts[coverage(span, ordered)] += count
        for span, count in (gold - predicted).items():
            if span[2] == label:
                misses[error_type(span, predicted)] += count
        for span, count in (predicted - gold).items():
            if span[2] == label:
                extras[error_type(span, gold)] += count
    return misses, extras, coverage_counts


def main():
    reference = read_records("reference_en_grouped.jsonl", REFERENCE_SHA256)
    predictions = read_records("presidio_predictions.jsonl", PREDICTIONS_SHA256)
    if reference.keys() != predictions.keys():
        raise SystemExit("Record IDs differ between the reference and predictions.")
    print(f"Records: {len(reference)}")
    for label in ("PERSON", "PHONE_NUMBER"):
        print(f"\n{label}")
        misses, extras, coverage_counts = analyze(reference, predictions, label)
        report_counts("False negatives", misses)
        report_counts("False positives", extras)
        report_counts("Reference spans by coverage (all predicted labels)", coverage_counts)


if __name__ == "__main__":
    main()
