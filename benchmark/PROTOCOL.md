# Codex with and without Engineering Harness

A local comparison on three historical packaging regressions covering platform tag dispatch, parser diagnostics, and dataclass serialization compatibility. Each task has two arms with a fresh copy of the same base source. The comparison measures these three tasks. It does not estimate a SWE-bench score.

## Fixed design

Use Codex CLI 0.180.0-alpha.5, model gpt-6.2-sol, and medium effort in both arms. Plan A as baseline then Harness, B as Harness then baseline, and C as baseline then Harness. Run one arm at a time. Allow up to six initial starts, with up to one resume per arm in pair A. Each arm has 120 seconds total model time including its resume. Stop after 720 model seconds or 900 seconds for the experiment, whichever comes first. Reserve up to three minutes for targeted checks within that ceiling.

Each model receives the same task text and the same history-free base source for its pair. Keep upstream solution references, the gold tree, hidden tests, journals, and other arms outside the worker's readable and writable filesystem. Provide a trusted checkout with no remotes and a clean local reference for diffing. Disable web search, network for agent commands, subagents, third-party tools, and approvals. Verify isolation with a synthetic canary before a model request. Verify that the local Codex model works with the existing ChatGPT subscription and capture its rate-limit snapshot. If any requirement fails, record BLOCKED. Keep the chosen task and order. Paid APIs and credit purchases are outside scope.

In the Harness arm the controller attaches the existing Harness to the fresh worker tree and uses its genuine project plan and checks. The controller runs trace and process verification against pinned inputs and actual session evidence. It records open gates when the required evidence is absent. The baseline receives the same task and normal CLI capabilities, including resume. Run the same hidden evaluator against both final patches in a fresh test environment. Confirm that the evaluator's SHA-256 is unchanged before and after, and calibrate it on known base and fixed revisions in advance.

For pair A stop the worker process group at the first verified code change to the task source. Record the observed diff and stop time. Resume once by explicit session ID in the same directory with the remaining time and the same isolation rules. Apply this trigger to both arms. If the checkpoint or session ID is absent, record the exact condition. Count a new session separately. Record video only if it captures actual interruption and resumption.

A trusted local adapter may separately check duplicate commit, PR and email effects against a synthetic journal with one stable business key per effect. Verify exactly one dispatch and recover the confirmed effect on retry. This checks code that calls the guard. It does not measure protection against an adapter or actor bypassing that entry point.

## Per-arm record

Record CLI version, model, effort, task and arm, base and evaluator digests, patch digest, wall and model time, exit reason, checkpoint and resume, attempts, manual interventions, and the agent's claim about success. Compare the claim with the independent test receipt. Track measured token counts and subscription rate-limit snapshots separately. Record missing metrics as unavailable. Summarize counts and paired differences with all attempts, including failures and blocks. Review sanitized evidence independently before any publication.

## Observed pilot and amendments

The initial nested macOS sandbox check failed before a model request. The independent outer named permission profile was then tested with worker read/write, evaluator read-only, hidden canary access denied, and network denied. Both arms share the same global AGENTS.md; only the treatment has an attached project and executable Harness gate/guard. This is an ablation of the executable layer, not a completely unconfigured Codex baseline.

Six initial model starts were completed. On pair A both processes were stopped at an observed source-code change and successfully resumed using the same session. The baseline's first resume invocation was rejected before any model turn because fresh-only CLI flags were present; the corrected invocation used the same session within the original time budget. This infrastructure failure is kept in the results. Both pair C arms reached their wall deadline; their frozen candidates were graded independently. No arm was silently rerun or replaced.

See [RESULTS.json](RESULTS.json), [summary](README.md), [sanitized events](events-sanitized.json), [patches](patches/), and [pair A replay](PAIR-A-replay.mp4). The initial protocol is kept as [PROTOCOL-initial.md](PROTOCOL-initial.md). The video is a compressed replay of recorded event receipts, not a live screen recording. Full private raw logs remain local; sanitized event sequences and hashes are public.
