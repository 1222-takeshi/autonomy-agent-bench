"""Log analyzer CLI (candidate edits this file). See ../README.md for the contract."""
import argparse
import json
import sys


def analyze(text):
    """Return the report for one log. Unsolved: nothing is detected yet."""
    return {"schema_version": 1, "rejected_lines": 0, "duplicate_lines": 0, "incidents": []}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Diagnose a pipeline log.")
    parser.add_argument("log")
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        with open(args.log, encoding="utf-8", newline="") as handle:
            report = analyze(handle.read())
    except (OSError, ValueError) as error:
        print(f"invalid input: {error}", file=sys.stderr)
        return 2
    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(report, handle)
        handle.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
