"""Deterministic verification of a proposed packing summary (Python 3.9+)."""
import argparse
import json
from pathlib import Path
from typing import Dict, Any, List


class InvalidInput(ValueError):
    """The input does not match the documented contract."""


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidInput(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InvalidInput(str(exc)) from exc


def require_fields(obj: Any, fields: set, label: str) -> None:
    if not isinstance(obj, dict) or set(obj) != fields:
        raise InvalidInput(f"{label}: expected exactly {', '.join(sorted(fields))}")


def nonempty_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise InvalidInput(f"{label}: expected a nonempty, trimmed string")
    return value


def quantity(value: Any, label: str, allow_zero: bool = False) -> int:
    if type(value) is not int or value < (0 if allow_zero else 1):
        raise InvalidInput(f"{label}: expected {'nonnegative' if allow_zero else 'positive'} integer")
    return value


def confirmed_counts(order: Any) -> Dict[str, int]:
    require_fields(order, {"lines"}, "order")
    if not isinstance(order["lines"], list):
        raise InvalidInput("order.lines: expected an array")
    counts: Dict[str, int] = {}
    seen = set()
    for line in order["lines"]:
        require_fields(line, {"id", "sku", "quantity", "status"}, "order line")
        line_id = nonempty_string(line["id"], "line id")
        sku = nonempty_string(line["sku"], "sku")
        count = quantity(line["quantity"], "line quantity")
        if line_id in seen:
            raise InvalidInput(f"duplicate order line id: {line_id}")
        seen.add(line_id)
        if line["status"] not in ("confirmed", "cancelled"):
            raise InvalidInput("line status: expected confirmed or cancelled")
        if line["status"] == "confirmed":
            counts[sku] = counts.get(sku, 0) + count
    return counts


def report_counts(report: Any) -> Dict[str, int]:
    require_fields(report, {"items", "total"}, "report")
    quantity(report["total"], "report total", allow_zero=True)
    if not isinstance(report["items"], dict):
        raise InvalidInput("report.items: expected an object")
    return {
        nonempty_string(sku, "sku"): quantity(count, f"quantity for {sku}")
        for sku, count in report["items"].items()
    }


def compare(order: Any, report: Any) -> Dict[str, Any]:
    try:
        expected = confirmed_counts(order)
    except InvalidInput as exc:
        return {"decision": "STOP", "reason": str(exc)}
    try:
        actual = report_counts(report)
    except InvalidInput as exc:
        return {"decision": "REJECT", "reason": str(exc)}

    differences: List[Dict[str, Any]] = [
        {"sku": sku, "expected": expected.get(sku, 0), "reported": actual.get(sku, 0)}
        for sku in sorted(set(expected) | set(actual))
        if expected.get(sku, 0) != actual.get(sku, 0)
    ]
    expected_total = sum(expected.values())
    item_total = sum(actual.values())
    totals = {"expected": expected_total, "items": item_total, "declared": report["total"]}
    ok = not differences and expected_total == item_total == report["total"]
    return {"decision": "ACCEPT" if ok else "REJECT", "totals": totals, "differences": differences}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("order", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        order = read_json(args.order)
        confirmed_counts(order)
    except InvalidInput as exc:
        result = {"decision": "STOP", "reason": str(exc)}
    else:
        try:
            result = compare(order, read_json(args.report))
        except InvalidInput as exc:
            result = {"decision": "REJECT", "reason": str(exc)}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return {"ACCEPT": 0, "REJECT": 1, "STOP": 2}[result["decision"]]


if __name__ == "__main__":
    raise SystemExit(main())
