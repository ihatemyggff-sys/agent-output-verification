# Harness V4: execution guard

An actual, dependency-free component extracted from GRB Engineering Harness V4. The guard validates an agent's proposed call against a host-owned authorization, reserves the operation before dispatch, validates a structured tool reply, independently observes the effect, and records what really happened.

This is **not** the full proprietary Harness, nor a general-purpose sandbox. It is a local, opt-in execution boundary for cooperating adapters.

## Run it

Python 3.9+ on macOS or Linux (uses POSIX file locks). No model, credentials, network, package installation or external services needed.

```sh
git clone https://github.com/ihatemyggff-sys/agent-output-verification.git
cd agent-output-verification/harness-guard
python3 -B checks/test_guard.py
```

The nine original regression tests print a machine-readable summary. They deliberately send malformed responses and incorrect effects, change permissions, race concurrent invocations, and abruptly exit a child process after a real temporary-file write. Recovery observes the existing effect instead of dispatching again.

| Scenario | Local result |
|---|---|
| Malformed or incorrect replies | 11 rejected, zero payloads consumed |
| Valid authorized reply and effect | PASS, one write |
| Stale or expanded authority | Zero unauthorized writes |
| Child exits after effect | Five authorized recovery transitions, one original write |
| Concurrent request and retry | Three requests, one write, one consumed payload |
| Uncertain, untracked or incorrect effect | BLOCKED |
| Journal tamper or symlink | BLOCKED |

[Actual test receipt](result.json) · [Original test suite](checks/test_guard.py)

## Use the real interface

```python
from project.guard import run_guard

receipt = run_guard(
    private_directory,        # host-owned directory, mode 0700
    proposed_request,         # closed schema; stable business key
    tool="save",
    inputs={"n": int},
    outputs={"n": int},
    expected={"n": 2},        # derived independently by the host
    authorize=current_authority,  # trusted host callback
    execute=dispatch,         # returns UTF-8 structured result bytes
    observe=authoritative_read,   # reads independently observed local effect
)
```

The caller owns the callbacks and supplies current authority independently of the agent. The complete working caller is the `Adapter` class in [checks/test_guard.py](checks/test_guard.py). The host must keep the same private directory and business key across retries.

- `PASS`: validated response, confirmed effect and current authorization; only then is a payload returned.
- `RECOVERED`: confirms an existing effect; no new dispatch and no fresh payload.
- `BLOCKED`: denial, uncertainty, invalid reply or effect; do not certify success.
- A durable reservation is written before dispatch. An ambiguous reservation is not automatically replayed.

## What was extracted

`project/guard.py`, `project/observe.py`, and `checks/test_guard.py` are byte-identical to the local V4 source/test files. `project/trace.py` includes only the two regular expressions and two helper functions imported by the guard. [Provenance hashes](PROVENANCE.json) record this boundary. No private project settings, customer records, integrations, credentials, or agent histories are included.

The guard uses filesystem locks and a hash-linked journal to detect malformed records and broken links. It assumes trusted host callbacks and a protected state directory. It cannot prevent a malicious host, a direct tool bypass, complete journal loss or a malicious rewrite with no independent anchor. It is not an actual bank, email, or GitHub PR integration. A synthetic local file effect is not a proof of universal exactly-once delivery.

See the [paired real-agent benchmark](../benchmark) for separate model experiments, and [the complete product overview](https://github.com/ihatemyggff-sys) for the private system's wider architecture.
