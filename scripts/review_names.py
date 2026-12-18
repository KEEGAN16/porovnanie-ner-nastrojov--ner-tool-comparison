"""Review proposed PERSON boundaries locally and export a second reference."""

import argparse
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
DRAFT = SAMPLE.with_name("name_recheck.json")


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


def load_answers(candidates, path):
    if not path.exists():
        return {}
    review = json.loads(path.read_text(encoding="utf-8"))
    if (review["sample_sha256"] != EXPECTED_SHA256
            or review["reference_sha256"] != REFERENCE_SHA256
            or review["candidates"] != list(candidates)):
        raise SystemExit("The saved review belongs to different inputs or candidates.")
    answers = review["answers"]
    if not answers.keys() <= candidates.keys() or not set(answers.values()) <= {"m", "k", "u"}:
        raise SystemExit("Invalid saved review decisions.")
    return answers


def save_answers(candidates, answers, path):
    review = {
        "sample_sha256": EXPECTED_SHA256,
        "reference_sha256": REFERENCE_SHA256,
        "candidates": list(candidates),
        "answers": answers,
    }
    save_atomic(path, (json.dumps(review, indent=2) + "\n").encode("utf-8"))


def review_candidates(candidates, answers, previous=None):
    keys = [key for key in candidates if previous is None or previous[key] != "m"]
    numbers = {key: i for i, key in enumerate(candidates, 1)}
    index = next((i for i, key in enumerate(keys) if key not in answers), len(keys))
    while index < len(keys):
        key = keys[index]
        _, _, text, parts = candidates[key]
        start, end = parts[0]["start"], parts[-1]["end"]
        context = text[max(0, start - 65):start] + "[[" + text[start:end] + "]]" + text[end:end + 65]
        print(f"\n{index + 1}/{len(keys)} | candidate #{numbers[key]} | record:start-end {key}")
        print(" + ".join(part["source_label"] for part in parts))
        print(" ".join(context.split()))
        prior = answers.get(key) or (previous or {}).get(key)
        if prior:
            print(f"Previous decision: {prior}")
        choice = input("m=merge, k=keep separate, u=uncertain, f=full text, b=back, q=pause > ").strip().lower()
        if choice == "f":
            print(text[:start] + "[[" + text[start:end] + "]]" + text[end:])
            continue
        if choice == "q":
            return False
        if choice == "b":
            index = max(0, index - 1)
        elif choice in {"m", "k", "u"}:
            answers[key] = choice
            save_answers(candidates, answers, DECISIONS if previous is None else DRAFT)
            index += 1
    return True


def recheck(candidates, previous):
    if len(previous) != len(candidates):
        raise SystemExit("Finish the initial review before using --recheck.")
    answers = load_answers(candidates, DRAFT)
    if any(previous[key] == "m" for key in answers):
        raise SystemExit("The draft conflicts with the completed review. Check name_recheck.json.")
    if not review_candidates(candidates, answers, previous):
        print(f"Recheck paused. Decisions saved in draft: {len(answers)}. Resume with --recheck.")
        return None
    return {**previous, **answers}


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recheck", action="store_true",
                        help="Revisit only separate and uncertain decisions")
    args = parser.parse_args()
    samples = read_verified(SAMPLE, EXPECTED_SHA256)
    references = read_verified(REFERENCE, REFERENCE_SHA256)
    candidates = find_candidates(samples, references)
    answers = load_answers(candidates, DECISIONS)
    print(f"Candidates: {len(candidates)} | Reviewed: {len(answers)}")
    if args.recheck:
        answers = recheck(candidates, answers)
        if answers is None:
            return
        save_answers(candidates, answers, DECISIONS)
        DRAFT.unlink(missing_ok=True)
    elif not review_candidates(candidates, answers):
        print(f"Paused. Reviewed: {len(answers)}/{len(candidates)}")
        return
    results = Counter(answers.values())
    print(f"\nMerged: {results['m']} | Kept separate: {results['k']} | Uncertain: {results['u']}")
    export_reference(references, candidates, answers)


if __name__ == "__main__":
    main()
