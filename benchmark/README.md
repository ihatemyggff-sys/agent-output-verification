# GRB Engineering Harness — paired reliability pilot

**Six real Codex runs, three historical upstream bugs, one model.** A controlled pilot of the executable verification layer on top of shared global agent instructions. Not an official SWE-bench score, and not a full clean-room comparison without any Harness instructions.

| Real upstream regression | Instructions-only baseline | Project Harness + G03/guard |
|---|---:|---:|
| [packaging #1610](https://github.com/pypa/packaging/pull/1610) — iPadOS platform tags | PASS, 54.970 s | PASS, 63.304 s |
| [packaging #1554](https://github.com/pypa/packaging/pull/1554) — premature exception formatting | FAIL, 74.229 s | FAIL, 66.665 s |
| [packaging #1548](https://github.com/pypa/packaging/pull/1548) — old dict-state pickle | PASS, timed out at 120.135 s | PASS, timed out at 120.031 s |

**2/3 passing frozen patches in each arm.** Two agent success claims were contradicted by the outside regression evaluator on task B. The treatment's actual G03 and guarded local receipt explicitly recorded FAIL, rather than certifying that job as ready. The baseline was also graded by the same protected evaluator for fairness. No improvement in task-solving rate or speed is demonstrated by this sample. Formal TRACE/PROCESS and the full multi-agent lifecycle were not certified.

## Recovery evidence

For pair A, both sessions were genuinely SIGKILLed after a source-code change and resumed with the same session ID. The final patches are byte-identical (SHA-256 `82e1f340d3af90971845942802f1afd73dd433f433e2905247f94235cac2b504`). A first baseline resume command failed before a model turn due to fresh-only flags; the correction and failed attempt are disclosed. The evaluator remained unchanged and was outside the worker's readable/writable area.

[19-second replay of recorded events](PAIR-A-replay.mp4) · [recovery receipt](PAIR-A-evidence.json). This is an event-log replay, not contemporaneous screen footage. No actual third-party commit, pull request or email was issued. Separately, the existing cooperative guard was tested against synthetic commit/PR/email adapters: one dispatch each, subsequent same-key retry verified the prior effect; not protection against bypassing the adapter.

## Reproduce the regression grading

Python 3.12 and Git are needed. Run in a disposable isolated test environment, without secrets or credentials. The candidate code is untrusted until evaluated. All source revisions and archival hashes are pinned in `RESULTS.json`; `evaluate.py` is the unchanged grading code. Prepare one frozen candidate from a local downloaded archive or the pinned public source:

```sh
python3 reproduce.py A baseline --output /tmp/grb-candidate-A
# Run the evaluator from a separately protected read-only environment.
python3 -IB evaluate.py /tmp/grb-candidate-A 1610
```

For B use PR 1554 and for C use PR 1548. Both arm labels are `baseline` and `harness`. Each patch is included. The private executable Harness is not distributed by this repository, so an outside user can independently replay grading on the supplied patches, **not** the full treatment orchestration. Access to a releasable implementation and independent external reproduction remain open.

## Resources and limitations

- Six initial starts, two successful same-session resumes, one additional rejected CLI invocation before a model turn. One controller syntax correction; no manual edits of candidate source.
- Model wall-time totals: 249.334 seconds baseline, 250.000 treatment. Run wall-time 654.839 seconds including preparation between arms. Account-wide weekly quota 70% before/after (rounded); no additional paid credits or API spend. Four completed usage receipts cover 621,418 input tokens (569,726 cached inputs) and 9,173 output tokens. Killed/timed-out turns lack complete usage, so actual totals are unknown.
- All six targeted tests are included, including FAIL and timeout. More tasks, an independent reviewer, a genuinely clean no-global-instructions control and external reproducibility are needed before a broad advantage claim.
- This pilot uses a local synthetic guarded receipt, not real external PR or payment operations. No publication or delivery was authorized for failed results.

See [protocol](PROTOCOL.md), [complete results](RESULTS.json), [sanitized event sequence](events-sanitized.json) and [all patches](patches/). The upstream packaging materials are distributed under the accompanying [upstream licenses](licenses/LICENSE). The original project and its contributors are credited via the pinned PR references.
