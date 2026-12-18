"""Review proposed PERSON boundaries locally and export a second reference."""

import hashlib
import json
from collections import Counter
from itertools import islice
from pathlib import Path
from tempfile import NamedTemporaryFile

from prepare_reference import name_chains
from profile_entities import EXPECTED_SHA256, SAMPLE


REFERENCE = SAMPLE.with_name("reference_en.jsonl")
REFERENCE_SHA256 = "2afe3cb0311071d1fb3f288356840f903821b3f33fc207785d07dcbca1add337"
DECISIONS = Path(__file__).resolve().parents[1] / "config/name_review.json"
GROUPED = SAMPLE.with_name("reference_en_grouped.jsonl")


def read_verified(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise SystemExit(f"Unexpected SHA-256 for {path.name}. Check the input files.")
    return [json.loads(line) for line in data.splitlines()]


def save_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def find_candidates(samples, references):
    candidates = {}
    for number, (sample, row) in enumerate(zip(samples, references, strict=True), 1):
        if row["record_id"] != number:
            raise ValueError(f"Unexpected record ID on line {number}")
        text = sample["source_text"]
        entities = row["entities"]
        people = (i for i, e in enumerate(entities) if e["label"] == "PERSON")
        for size in name_chains(text, entities):
            indices = list(islice(people, size))
            if size > 1:
                parts = entities[indices[0]:indices[-1] + 1]
                key = f"{number}:{parts[0]['start']}-{parts[-1]['end']}"
                if key in candidates:
                    raise ValueError(f"Duplicate candidate {key}")
                candidates[key] = (number, indices, text, parts)
    return candidates


def load_answers(candidates):
    if not DECISIONS.exists():
        return {}
    review = json.loads(DECISIONS.read_text(encoding="utf-8"))
    if (review["sample_sha256"] != EXPECTED_SHA256
            or review["reference_sha256"] != REFERENCE_SHA256
            or review["candidates"] != list(candidates)):
        raise SystemExit("The saved review belongs to different inputs or candidates.")
    answers = review["answers"]
    if not answers.keys() <= candidates.keys() or not set(answers.values()) <= {"m", "k", "u"}:
        raise SystemExit("Invalid saved review decisions.")
    return answers


def save_answers(candidates, answers):
    review = {
        "sample_sha256": EXPECTED_SHA256,
        "reference_sha256": REFERENCE_SHA256,
        "candidates": list(candidates),
        "answers": answers,
    }
    save_atomic(DECISIONS, (json.dumps(review, indent=2) + "\n").encode("utf-8"))


def review_candidates(candidates, answers):
    keys = list(candidates)
    index = next((i for i, key in enumerate(keys) if key not in answers), len(keys))
    while index < len(keys):
        key = keys[index]
        _, _, text, parts = candidates[key]
        start, end = parts[0]["start"], parts[-1]["end"]
        context = text[max(0, start - 65):start] + "[[" + text[start:end] + "]]" + text[end:end + 65]
        print(f"\n{index + 1}/{len(keys)} | record:start-end {key}")
        print(" + ".join(part["source_label"] for part in parts))
        print(" ".join(context.split()))
        if key in answers:
            print(f"Previous decision: {answers[key]}")
        choice = input("m=merge, k=keep separate, u=uncertain, b=back, q=pause > ").strip().lower()
        if choice == "q":
            return False
        if choice == "b":
            index = max(0, index - 1)
        elif choice in {"m", "k", "u"}:
            answers[key] = choice
            save_answers(candidates, answers)
            index += 1
    return True


def export_reference(references, candidates, answers):
    replacements = {}
    removed = set()
    for key, (number, indices, _, parts) in candidates.items():
        if answers[key] == "m":
            replacements[number, indices[0]] = parts[-1]["end"]
            removed.update((number, i) for i in indices[1:])

    counts = Counter()
    lines = []
    for row in references:
        entities = []
        for index, entity in enumerate(row["entities"]):
            position = (row["record_id"], index)
            if position in removed:
                continue
            entities.append({
                "start": entity["start"],
                "end": replacements.get(position, entity["end"]),
                "label": entity["label"],
            })
            counts[entity["label"]] += 1
        lines.append(json.dumps({"record_id": row["record_id"], "entities": entities}))
    data = ("\n".join(lines) + "\n").encode("utf-8")
    save_atomic(GROUPED, data)
    print(f"Records: {len(lines)} | PERSON: {counts['PERSON']} | All spans: {counts.total()}")
    print(f"Output: {GROUPED.name}")
    print(f"Grouped SHA-256: {hashlib.sha256(data).hexdigest()}")


def main():
    samples = read_verified(SAMPLE, EXPECTED_SHA256)
    references = read_verified(REFERENCE, REFERENCE_SHA256)
    candidates = find_candidates(samples, references)
    answers = load_answers(candidates)
    print(f"Candidates: {len(candidates)} | Reviewed: {len(answers)}")
    if not review_candidates(candidates, answers):
        print(f"Paused. Reviewed: {len(answers)}/{len(candidates)}")
        return
    results = Counter(answers.values())
    print(f"\nMerged: {results['m']} | Kept separate: {results['k']} | Uncertain: {results['u']}")
    export_reference(references, candidates, answers)


if __name__ == "__main__":
    main()
