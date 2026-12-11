"""Measure provided reference/observed data offline; never invent missing evidence."""

import argparse
import hashlib
import json
from pathlib import Path

from commerce_core.provider_validation import bounded_read
from commerce_core.quality import QualityBatch, evaluate
from pydantic import ValidationError


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        content = bounded_read(args.input, 2 * 1024 * 1024)
        batch = QualityBatch.model_validate_json(content)
        report = {**evaluate(batch), "input_sha256": hashlib.sha256(content).hexdigest()}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(report, output, ensure_ascii=False, indent=2, allow_nan=False)
            output.write("\n")
    except (OSError, ValidationError, ValueError):
        # Validation exceptions include input text. Expose only a stable code.
        parser.exit(2, "QUALITY_INPUT_OR_OUTPUT_INVALID\n")
    print("Quality report written; real release gates remain unevaluated")


if __name__ == "__main__":
    main()
