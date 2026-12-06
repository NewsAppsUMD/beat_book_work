#!/usr/bin/env python3
"""
CLI utility to combine all JSON files in a directory into a single JSON file
named after that directory.
"""

import json
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="Combine all JSON files in a directory into one JSON file"
    )
    parser.add_argument("directory", help="Directory containing JSON files to combine")
    parser.add_argument(
        "--output",
        help="Path for the combined JSON file "
        "(default: <directory-name>.json next to the directory)",
    )
    args = parser.parse_args()

    directory = Path(args.directory)
    if not directory.is_dir():
        parser.error(f"Not a directory: {directory}")

    output = Path(args.output) if args.output else directory.parent / f"{directory.name}.json"

    combined = []
    files = sorted(directory.glob("*.json"))
    for path in files:
        # Skip the output file if it lives inside the directory being combined.
        if path.resolve() == output.resolve():
            continue
        with open(path) as f:
            combined.append(json.load(f))

    with open(output, "w") as f:
        json.dump(combined, f, indent=2)

    print(f"Combined {len(combined)} JSON files into {output}")


if __name__ == "__main__":
    main()
