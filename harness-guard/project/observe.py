"""Summarize selected local JSONL records without printing free text, paths or identifiers."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import stat
import sys

# These labels must describe the actual run, supplied by the measurement harness.
CONDITIONS = ("scenario", "environment", "workload", "configuration", "case")
MAX_BYTES = 8 * 1024 * 1024


def summarize(path, compare=False):
    path = Path(path)
    if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode) or path.stat().st_size > MAX_BYTES:
        raise ValueError("Select a regular JSONL file under 8 MiB")
    durations, counts, conditions = [], Counter(), Counter()
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Measurement file grew beyond limit")
    for i, raw in enumerate(data.splitlines(), 1):
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
            if not isinstance(row, dict):
                raise ValueError()
            ms = row.get("duration_ms")
            status = row.get("status")
            if ms is not None:
                if type(ms) not in (int, float) or not 0 <= ms <= 86400000:
                    raise ValueError()
                durations.append(ms)
            if status is not None:
                if type(status) != int or not 100 <= status <= 599:
                    raise ValueError()
                counts[str(status // 100)+"xx"] += 1
            if ms is None and status is None:
                raise ValueError()
            if compare:
                fields = [row.get(k) for k in CONDITIONS]
                if ms is None or any(type(v) is not str or not v.strip() for v in fields):
                    raise ValueError()
                # Keep labels only in memory. No raw events enter the report.
                conditions[tuple(fields)] += 1
        except (TypeError, ValueError, UnicodeError):
            raise ValueError(f"Line {i} lacks valid measurements or comparable conditions") from None
    if not counts and not durations:
        raise ValueError("Empty measurement set")
    durations.sort()
    def quantile(q):
        return durations[math.ceil(q*len(durations))-1] if durations else None
    report = dict(timed_samples=len(durations), http_classes=dict(counts), p50_ms=quantile(.5),
                  p95_ms=quantile(.95), source_sha256=hashlib.sha256(data).hexdigest())
    return report, conditions


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--after", type=Path)
    args = p.parse_args()
    before, mix = summarize(args.input, args.after is not None)
    if args.after is None:
        print(json.dumps(before))
        return
    after, new_mix = summarize(args.after, True)
    if mix != new_mix:
        raise ValueError("Scenario, environment, workload, configuration or case counts differ")
    print(json.dumps({"before":before,"after":after,"comparable_recorded_conditions":True,
                      "p95_delta_ms":after["p95_ms"]-before["p95_ms"]}))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        print(json.dumps({"status":"BLOCKED","reason":str(error) if isinstance(error,ValueError)
                          else type(error).__name__}))
        sys.exit(2)
