"""Prepare a reproducible English sample from AI4Privacy PII-Masking-300k."""

import argparse
import hashlib
import json
import random
from pathlib import Path
from tempfile import NamedTemporaryFile

from datasets import load_dataset


REVISION = "0f43c9c86f5843a70b635ecc6ed7aadce4b8fbb2"
SOURCE_URL = (
    "https://huggingface.co/datasets/ai4privacy/pii-masking-300k/"
    f"resolve/{REVISION}/data/validation/1english_openpii_8k.jsonl"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output", type=Path, default=Path("data/processed/sample_en.jsonl")
    )
    args = parser.parse_args()

    if args.size < 1:
        parser.error("--size must be positive")

    records = load_dataset(
        "json", data_files={"validation": SOURCE_URL}, split="validation"
    )
    if args.size > len(records):
        parser.error(f"--size exceeds the available {len(records)} records")

    rng = random.Random(args.seed)
    indices = sorted(rng.sample(range(len(records)), args.size))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with NamedTemporaryFile(dir=args.output.parent, delete=False) as tmp:
        temp_path = Path(tmp.name)

    try:
        with temp_path.open("wb") as stream:
            for index in indices:
                record = records[index]
                if not isinstance(record.get("source_text"), str):
                    raise ValueError(f"Missing source_text at source index {index}")
                if record.get("privacy_mask") is None:
                    raise ValueError(f"Missing privacy_mask at source index {index}")

                line = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
                stream.write(line)
                digest.update(line)

        temp_path.replace(args.output)
    finally:
        temp_path.unlink(missing_ok=True)

    print(f"Saved {args.size} of {len(records)} records to {args.output}")
    print(f"Revision: {REVISION} | split: validation | seed: {args.seed}")
    print(f"SHA-256: {digest.hexdigest()}")


if __name__ == "__main__":
    main()