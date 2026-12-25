# Agent Output Verification

[![Verification](https://github.com/ihatemyggff-sys/agent-output-verification/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/ihatemyggff-sys/agent-output-verification/actions/workflows/verify.yml)

**Two runnable components for controlled AI-assisted execution.**

[**Start with the actual Harness V4 execution guard →**](harness-guard)  
Extracted source: host-owned authorization, strict tool-response validation, durable operation reservations, independent effect checks and recovery. Nine original local tests passed, including abrupt process exit, concurrency, malformed replies and revoked permissions. [Run it yourself](harness-guard#run-it).

The small standalone verifier below illustrates a different, deterministic quality-gate failure.

An agent proposes a packing summary. Its JSON is valid and the aggregate quantity is correct, but it silently swaps one mug for one pen. A total-only check accepts the proposal; this verifier rejects it before any downstream action.

| SKU | Confirmed order | Proposed report |
| --- | ---: | ---: |
| mug | 5 | 4 |
| pen | 3 | 4 |
| **Total** | **8** | **8** |

## Reproduce in under a minute

Python 3.9+; no packages, API keys, AI model, or Docker required. From the repository directory:

```sh
python3 verify.py examples/order.json examples/wrong.json
# REJECT, exit 1; both incorrect quantities identified.
python3 verify.py examples/order.json examples/correct.json
# ACCEPT, exit 0.
python3 -m unittest discover -s tests -v
```

[Actual terminal output](demo.txt) · [Verifier](verify.py) · [Tests](tests/test_verify.py)

## How it works

```text
Independent order JSON ──> validate source ──> confirmed counts by SKU
                                                    │
Candidate report JSON ──> validate report ──> exact comparison
                                                    │
                                         ACCEPT / REJECT / STOP
```

- **ACCEPT (0):** each expected SKU quantity and both totals match.
- **REJECT (1):** invalid candidate or mismatch; never approve based on total alone.
- **STOP (2):** unreadable or invalid source; repairing the source takes precedence over retrying the agent.
- Repeated order-line IDs and duplicate JSON keys are rejected; cancelled lines do not count.
- Positive integer quantities are strict (including excluding booleans); a zero total is allowed for empty orders.
- Each mismatch is returned, sorted by SKU.

### Input contract

Source: an object with `lines`, an array of objects with exactly `id`, `sku`, `quantity` and `status` (confirmed/cancelled). IDs must be unique; multiple confirmed lines of the same SKU are summed. Report: an object containing `items` (SKU to positive integer quantity; zero quantities omitted) and `total` (nonnegative integer). Unknown fields, malformed JSON and duplicate keys are invalid.

## Continuous verification

The same regression suite runs automatically on each push to main and pull request. The [first clean GitHub Actions run](https://github.com/ihatemyggff-sys/agent-output-verification/actions/runs/51789365673) passed all 11 test methods on Ubuntu / Python 3.14.4. The badge reports the workflow's live status; no API keys or paid runners are required.

## What was tested

11 test methods cover all nine allocations of eight units, both discrepancies, cancelled lines, extra products, type confusion, total mismatch, duplicate IDs and JSON keys, malformed JSON, unknown source status, an empty order and CLI exit codes.

All nine allocations have the same aggregate total; only 5 mugs and 3 pens passes. This test isolates a semantic correctness failure, not a syntax failure.

## Real coding benchmark

[Three-pair, six-run reliability pilot](benchmark/README.md): actual Codex runs on upstream packaging bugs, protected evaluator, same-session SIGKILL recovery, all PASS/FAIL outcomes and replayable patches. Both arms passed 2/3 targeted tests; no superiority claim. The treatment recorded a rejected agent success claim as FAIL.

## Boundaries

The order-report verifier is a new, standalone implementation of the synthetic example documented in [my portfolio case study](https://github.com/ihatemyggff-sys/ihatemyggff-sys/blob/main/cases/agent-output-verification.md). That verifier is **not** an extract of the private Engineering Harness V4 source, nor a live model trace or a claim about production failure rates. It illustrates the separation of candidate generation from deterministic verification. The checker does not modify orders, retry an agent, issue shipments, or perform rollback; an integrating workflow must honor its exit status. It assumes the independently validated source is authoritative.

Built with AI assistance; scoped and verified against the example and regression tests.
