"""Strictly compare synthetic classifier runs with matching evaluation receipts."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import re

FIELDS = ("dataset", "split", "evaluator", "seed", "examples")
LABEL = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z")
REV = re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}\Z")

def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate key: {key}")
        out[key] = value
    return out

def validate(record):
    if not isinstance(record, dict) or set(record) != {"id", "receipt", "correct"}:
        raise ValueError("run must contain id, receipt and correct")
    if not isinstance(record["id"], str) or not LABEL.fullmatch(record["id"]):
        raise ValueError("invalid run id")
    facts = record["receipt"]
    if not isinstance(facts, dict) or set(facts) != set(FIELDS):
        raise ValueError("receipt fields must be dataset, split, evaluator, seed and examples")
    for key in FIELDS[:3]:
        if not isinstance(facts[key], str) or not REV.fullmatch(facts[key]):
            raise ValueError(f"invalid revision: {key}")
    if type(facts["seed"]) is not int or not 0 <= facts["seed"] <= 2**32 - 1:
        raise ValueError("invalid seed")
    if type(facts["examples"]) is not int or not 1 <= facts["examples"] <= 10**9:
        raise ValueError("invalid example count")
    if type(record["correct"]) is not int or not 0 <= record["correct"] <= facts["examples"]:
        raise ValueError("invalid correct count")

def compare(payload):
    if not isinstance(payload, dict) or set(payload) not in ({"baseline", "candidates"}, {"baseline", "candidates", "expected_repeat_seeds"}):
        raise ValueError("input must contain baseline and candidates")
    base, candidates = payload["baseline"], payload["candidates"]
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= 1000:
        raise ValueError("expected 1–1000 candidates")
    seen = set()
    for record in [base, *candidates]:
        validate(record)
        if record["id"] in seen:
            raise ValueError("duplicate run id")
        seen.add(record["id"])
    rows = []
    for record in candidates:
        mismatches = [key for key in FIELDS if base["receipt"][key] != record["receipt"][key]]
        if mismatches:
            rows.append({"id": record["id"], "status": "REVIEW", "mismatches": mismatches})
        else:
            delta = Decimal(100) * (record["correct"] - base["correct"]) / base["receipt"]["examples"]
            rows.append({"id": record["id"], "status": "COMPARABLE", "delta_pp": f"{delta:+.2f}"})
    return rows

def repeat_gate(payload):
    """Check coverage for a caller-declared candidate variant, not uplift."""
    expected = payload["expected_repeat_seeds"]
    if (not isinstance(expected, list) or not 2 <= len(expected) <= 1000
            or any(type(seed) is not int or not 0 <= seed <= 2**32 - 1 for seed in expected)
            or len(set(expected)) != len(expected)):
        raise ValueError("expected repeat seeds must be distinct valid integers (2–1000)")
    base = payload["baseline"]["receipt"]
    covered = {r["receipt"]["seed"] for r in payload["candidates"]
               if all(r["receipt"][k] == base[k] for k in FIELDS if k != "seed")}
    missing = sorted(set(expected) - covered)
    return {"status": "HOLD" if missing else "COVERED",
            "observed_seeds": sorted(set(expected) & covered), "missing_seeds": missing}

def report(payload):
    rows = compare(payload)
    result = {"comparisons": rows}
    if "expected_repeat_seeds" in payload:
        result["repeat_gate"] = repeat_gate(payload)
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        with args.manifest.open("rb") as source:
            raw = source.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError("file exceeds 1 MiB")
        result = report(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
    except (OSError, ValueError, RecursionError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    print(json.dumps(result, indent=2))
    return int(any(row["status"] == "REVIEW" for row in result["comparisons"])
               or result.get("repeat_gate", {}).get("status") == "HOLD")

if __name__ == "__main__":
    raise SystemExit(main())
