"""Local, opt-in guard for trusted adapters. No SDK or network dependency.

The host owns a stable, private local directory and supplies the reviewed tool,
schemas, expected effect, callbacks and current authority independently of the
agent. Never use a callback that echoes an agent's proposal as authorization.
Use the SAME business key and directory across retries, forks and sessions.
Only cooperating clients are covered. Filesystem loss, a malicious host or a
tool bypassing this entry point require separate controls.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import time

if __package__:
    from .trace import ID, SHA256, unique_pairs
else:
    from trace import ID, SHA256, unique_pairs

LIMIT = 65536
EVENTS = ("start", "resume", "fork", "compaction", "delegation", "retry")
FIELDS = {"key", "req_ids", "revision", "agent", "tool", "target",
          "arguments", "event", "session"}


def _require(condition):
    if not condition:
        raise ValueError("invalid local guard contract")


def _canonical(obj):
    data = json.dumps(obj, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode()
    _require(len(data) <= LIMIT)
    return data


def _hash(obj):
    return hashlib.sha256(_canonical(obj)).hexdigest()


def _parse(raw):
    _require(type(raw) is bytes and 0 < len(raw) <= LIMIT)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)


def _identifier(value):
    return type(value) is str and len(value) <= 128 and ID.fullmatch(value)


def _shape(data, schema):
    """Flat closed schema. No Python bool/int coercion or unknown keys."""
    _require(type(data) is dict and type(schema) is dict and
             len(schema) <= 64 and data.keys() == schema.keys())
    for key, kind in schema.items():
        _require(_identifier(key) and kind in (str, int, bool) and type(data[key]) is kind)
        if kind is int:
            _require(abs(data[key]) < 2**53)
        if kind is str:
            _require(0 < len(data[key]) <= 4096 and len(data[key].encode()) <= 4096)
    return _canonical(data)


def _request(data, tool, inputs):
    if type(data) is bytes:
        data = _parse(data)
    _require(type(data) is dict and data.keys() == FIELDS)
    for key in FIELDS - {"req_ids", "arguments"}:
        _require(_identifier(data[key]))
    reqs = data["req_ids"]
    _require(type(reqs) is list and 0 < len(reqs) <= 64 and
             all(_identifier(x) for x in reqs) and len(set(reqs)) == len(reqs))
    _require(data["event"] in EVENTS and data["target"] in ("local", "synthetic")
             and data["tool"] == tool and SHA256.fullmatch(data["revision"]))
    _shape(data["arguments"], inputs)
    return _canonical(data)


def _payload(raw, outputs, expected):
    # Strict subset of MCP CallToolResult, after transport correlation by host.
    result = _parse(raw)
    _require(type(result) is dict and result.keys() ==
             {"isError", "content", "structuredContent"} and
             result["isError"] is False and result["content"] == [])
    _require(_shape(result["structuredContent"], outputs) == expected)
    return result["structuredContent"]


def _open_journal(directory):
    path = Path(directory)
    meta = path.lstat()
    _require(stat.S_ISDIR(meta.st_mode) and meta.st_uid == os.geteuid()
             and meta.st_mode & 0o077 == 0)
    fd = os.open(path / "guard.jsonl", os.O_RDWR | os.O_CREAT | os.O_APPEND |
                 os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        meta = os.fstat(fd)
        _require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and
                 meta.st_uid == os.geteuid() and meta.st_mode & 0o077 == 0)
        return os.fdopen(fd, "r+b", buffering=0)
    except BaseException:
        os.close(fd)
        raise


def run_guard(directory, request, *, tool, inputs, outputs, expected,
              authorize, execute, observe):
    """Run at most once under a stable key. Return payload ONLY on PASS.

    authorize() -> exact currently permitted request (including event/session).
    execute(key, arguments) -> UTF-8 bytes of a structured MCP result.
    observe(key) -> actual output dict, None only for confirmed absence;
    raise on uncertainty. It must read an independent, authoritative source.
    RECOVERED confirms an existing effect only. Never replay an ambiguous
    reservation automatically, even if the process died before dispatch.
    """
    started = time.monotonic()
    try:
        with _open_journal(directory) as log:
            # One append-only file is both the durable reservation and the
            # observe.py input. Detect partial lines and broken links. Whole
            # suffix loss or malicious rewrites require an independent anchor.
            previous = "0" * 64
            reservations = {}
            for line in iter(lambda: log.readline(LIMIT + 1), b""):
                _require(line.endswith(b"\n"))
                row = _parse(line)
                checksum = row.pop("sha256")
                _require(row["previous"] == previous and checksum == _hash(row))
                previous = checksum
                if row["reason"] == "reserved":
                    _require(row["key_sha256"] not in reservations)
                    reservations[row["key_sha256"]] = row["operation_sha256"]

            context = {}

            def record(status, reason):
                nonlocal previous
                row = dict(context, previous=previous, status_guard=status, reason=reason,
                           utc_ns=time.time_ns(),
                           duration_ms=round((time.monotonic() - started) * 1000, 3))
                previous = row["sha256"] = _hash(row)
                raw = _canonical(row) + b"\n"
                _require(log.write(raw) == len(raw))
                os.fsync(log.fileno())
                return dict(status=status, reason=reason, event_sha256=previous)

            def deny(reason):
                return record("BLOCKED", reason)

            try:
                snapshot = _request(request, tool, inputs)
                call = _parse(snapshot)
                _require(outputs)
                wanted = _shape(expected, outputs)
            except Exception:
                return deny("contract")
            key = call["key"]
            key_hash = _hash(key)
            # Agent/session are re-authorized on every transition. Changing
            # either cannot create a new reservation for the same key.
            action = {k: call[k] for k in FIELDS - {"agent", "session", "event"}}
            operation = _hash([_hash(action), hashlib.sha256(wanted).hexdigest()])
            context.update(key_sha256=key_hash, operation_sha256=operation,
                           agent_sha256=_hash(call["agent"]), tool_sha256=_hash(tool),
                           req_ids_sha256=_hash(call["req_ids"]), revision=call["revision"],
                           session_sha256=_hash(call["session"]), event=call["event"])

            def allowed():
                try:
                    return _request(authorize(), tool, inputs) == snapshot
                except Exception:
                    return False

            if not allowed():
                return deny("permission")
            if key_hash in reservations and reservations[key_hash] != operation:
                return deny("key_conflict")
            try:
                before = observe(key)
                if before is not None:
                    _require(_shape(before, outputs) == wanted)
                    if not allowed():
                        return deny("permission")
                    if key_hash not in reservations:
                        return deny("untracked_effect")
                    return record("RECOVERED", "verified_existing_effect")
            except Exception:
                return deny("preflight")
            if key_hash in reservations or call["event"] == "retry":
                return deny("uncertain_effect")

            # fsync before dispatch. No observer failure can remove this entry.
            record("PENDING", "reserved")
            if not allowed():
                return deny("permission")
            try:
                raw = execute(key, call["arguments"])
            except Exception:
                return deny("transport")
            try:
                payload = _payload(raw, outputs, wanted)
            except Exception:
                return deny("response")
            if not allowed():
                return deny("permission")
            try:
                _require(_shape(observe(key), outputs) == wanted)
            except Exception:
                return deny("effect")
            if not allowed():
                return deny("permission")
            return dict(record("PASS", "verified"), payload=payload)
    except Exception:
        return dict(status="BLOCKED", reason="journal")
