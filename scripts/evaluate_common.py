"""Strict span comparison for the two directly shared baseline categories."""

import argparse

from evaluate_presidio import (
    PREDICTION_MAP,
    PREDICTIONS_SHA256,
    REFERENCE_SHA256,
    collect_spans,
    read_records,
)


LABELS = ("EMAIL", "PHONE_NUMBER")
TOOLS = {
    "presidio": (PREDICTIONS_SHA256, PREDICTION_MAP),
    "scrubadub": (
        "fc903240bcb67d097c2ec37eee5454b052b1a0b6cda7a1df19c86d1bc3500d9d",
        {"email": "EMAIL", "phone": "PHONE_NUMBER"},
    ),
}


def ratio(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def print_scores(label, tp, fp, fn):
    precision = ratio(tp, tp + fp)
    recall = ratio(tp, tp + fn)
    f1 = ratio(2 * tp, 2 * tp + fp + fn)
    print(f"{label:<14} {tp:>4} {fp:>4} {fn:>4} {precision:>10.2%} {recall:>9.2%} {f1:>9.2%}")


def evaluate(gold, predicted):
    print(f"{'Label':<14} {'TP':>4} {'FP':>4} {'FN':>4} {'Precision':>10} {'Recall':>9} {'F1':>9}")
    total_tp = total_fp = total_fn = 0
    for label in LABELS:
        expected = gold[label]
        detected = predicted[label]
        if not expected and not detected:
            print(f"{label}: no instances, excluded")
            continue
        tp = (expected & detected).total()
        fp = detected.total() - tp
        fn = expected.total() - tp
        print_scores(label, tp, fp, fn)
        total_tp += tp
        total_fp += fp
        total_fn += fn
    print_scores("Micro", total_tp, total_fp, total_fn)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=TOOLS, help="Evaluate one tool (default: both)")
    args = parser.parse_args()
    reference = read_records("reference_en_grouped.jsonl", REFERENCE_SHA256)
    gold = collect_spans(reference, {})
    print(f"Records: {len(reference)} | Strict matching | Labels: {', '.join(LABELS)}")
    for tool in ([args.tool] if args.tool else TOOLS):
        checksum, mapping = TOOLS[tool]
        records = read_records(f"{tool}_predictions.jsonl", checksum)
        if reference.keys() != records.keys():
            raise SystemExit(f"Record IDs differ between the reference and {tool}.")
        print(f"\n{tool}")
        evaluate(gold, collect_spans(records, mapping))


if __name__ == "__main__":
    main()
