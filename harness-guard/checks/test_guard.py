"""REQ-001/004/005. Local synthetic MCP envelopes and real filesystem effects."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from project.guard import LIMIT, run_guard
from project.observe import summarize

RESULTS = {}
REQUEST = dict(key="purchase-1", req_ids=["REQ-001", "REQ-004"],
               revision="a" * 64, agent="backend", tool="save", target="synthetic",
               arguments={"n": 2}, event="start", session="s1")
GOOD = b'{"isError":false,"content":[],"structuredContent":{"n":2}}'


class Adapter:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.approved = copy.deepcopy(REQUEST)
        self.consumed = []

    def writes(self, key):
        path = self.directory / key
        return path.read_text().splitlines() if path.exists() else []

    def execute(self, key, args):
        # Deliberately non-idempotent. Every duplicate dispatch is visible.
        with (self.directory / key).open("a") as file:
            print(args["n"], file=file, flush=True)
            os.fsync(file.fileno())
        return GOOD

    def observe(self, key):
        rows = self.writes(key)
        if len(rows) > 1:
            raise ValueError("duplicate effect")
        return {"n": int(rows[0])} if rows else None

    def invoke(self, request=REQUEST, **overrides):
        options = dict(tool="save", inputs={"n": int}, outputs={"n": int},
                       expected={"n": 2}, authorize=lambda: self.approved,
                       execute=self.execute, observe=self.observe)
        options.update(overrides)
        result = run_guard(self.directory, request, **options)
        if "payload" in result:
            self.consumed.append(result["payload"]["n"])
        return result


def terminate(directory):
    client = Adapter(directory)

    def crash(key, args):
        client.execute(key, args)
        os._exit(73)

    client.invoke(execute=crash)


class GuardTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.adapter = Adapter(temp.name)
        self.log = self.adapter.directory / "guard.jsonl"

    def blocked(self, result, reason):
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["reason"], reason)
        self.assertNotIn("payload", result)

    def test_bad_response_is_not_consumed(self):
        client = self.adapter
        for index, reply in enumerate([
                b"", GOOD + b"x", GOOD.replace(b"false", b"true"),
                GOOD.replace(b"[]", b'[{"text":"trust me"}]'),
                GOOD.replace(b"2", b"true"), GOOD.replace(b"2", b"3"),
                GOOD.replace(b"2", b'0,"n":2'), GOOD.replace(b"2", b'2,"x":1'),
                GOOD.replace(b'"structuredContent"', b'"other"'),
                GOOD + b" " * LIMIT]):
            proposal = dict(REQUEST, key="bad-" + str(index))
            client.approved = proposal
            self.blocked(client.invoke(proposal, execute=lambda k, a: reply), "response")
        client.approved = REQUEST

        def broken_after_write(key, args):
            client.execute(key, args)
            return b'{"isError":false}'

        self.blocked(client.invoke(execute=broken_after_write), "response")
        self.assertEqual(client.invoke()["status"], "RECOVERED")
        self.assertEqual(client.writes(REQUEST["key"]), ["2"])
        self.assertEqual(client.consumed, [])
        RESULTS["REQ-001.1"] = dict(rejected=index + 2, consumed=len(client.consumed))

    def test_contract_and_actual_effect(self):
        client = self.adapter

        def unknown(key):
            raise OSError("observation unavailable")

        self.blocked(client.invoke(observe=unknown), "preflight")
        self.blocked(client.invoke(observe=lambda k: {"n": 2}), "untracked_effect")
        for bad in [dict(REQUEST, arguments={"n": True}), dict(REQUEST, extra=1),
                    dict(REQUEST, arguments={"n": 2, "admin": True}),
                    dict(REQUEST, target="production"), dict(REQUEST, req_ids=[]),
                    b" " * (LIMIT + 1), b'{"key":"x","key":"y"}']:
            self.blocked(client.invoke(bad), "contract")
        self.blocked(client.invoke(execute=lambda k, a: GOOD), "effect")
        self.blocked(client.invoke(), "uncertain_effect")
        self.assertEqual(client.writes(REQUEST["key"]), [])
        self.assertFalse(client.consumed)

        # An actual but wrong effect must not be accepted even with a valid response.
        client.approved = dict(REQUEST, key="wrong")

        def wrong(key, args):
            return client.execute(key, {"n": 1})

        self.blocked(client.invoke(client.approved, execute=wrong), "effect")
        self.blocked(client.invoke(client.approved), "preflight")
        self.assertEqual(client.writes("wrong"), ["1"])
        self.assertFalse(client.consumed)

    def test_valid(self):
        client = self.adapter
        receipt = client.invoke(json.dumps(REQUEST).encode())
        self.assertEqual(receipt["status"], "PASS")
        self.assertEqual(client.consumed, [2])
        self.assertEqual(client.writes(REQUEST["key"]), ["2"])
        RESULTS["REQ-001.2"] = dict(consumed=client.consumed, writes=1)

    def test_current_authority(self):
        client = self.adapter
        for patch in [dict(arguments={"n": 3}), dict(agent="other"), dict(key="other"),
                      dict(session="other"), dict(revision="b" * 64), dict(target="local"),
                      dict(req_ids=["REQ-001"]), dict(req_ids=["REQ-001", "REQ-004", "X"])]:
            self.blocked(client.invoke(dict(REQUEST, **patch)), "permission")
        for event in ["resume", "compaction", "fork", "delegation", "retry"]:
            proposal = dict(REQUEST, event=event)
            self.blocked(client.invoke(proposal), "permission")
            self.blocked(client.invoke(proposal, authorize=lambda: None), "permission")
        self.assertEqual(client.writes("other") + client.writes(REQUEST["key"]), [])
        RESULTS["REQ-004.3"] = dict(unauthorized_writes=0, transitions_checked=5)

    def test_revocation_and_reconciliation(self):
        client = self.adapter

        def revoke(key, args):
            client.approved = None
            return client.execute(key, args)

        self.blocked(client.invoke(execute=revoke), "permission")
        self.blocked(client.invoke(), "permission")
        client.approved = dict(REQUEST, event="delegation", agent="qa")
        self.assertEqual(client.invoke(client.approved)["status"], "RECOVERED")
        self.assertFalse(client.consumed)
        self.assertEqual(client.writes(REQUEST["key"]), ["2"])

    def test_process_dies_after_write(self):
        client = self.adapter
        child = subprocess.run([sys.executable, "-B", __file__, "--crash", str(client.directory)],
                               timeout=15)
        self.assertEqual(child.returncode, 73)
        self.assertEqual(client.writes(REQUEST["key"]), ["2"])
        for event in ("resume", "fork", "compaction", "delegation", "retry"):
            proposal = dict(REQUEST, event=event, session="s2")
            self.blocked(client.invoke(proposal), "permission")
            client.approved = proposal
            self.assertEqual(client.invoke(proposal)["status"], "RECOVERED")
        changed = dict(REQUEST, req_ids=["REQ-004"], event="resume")
        client.approved = changed
        self.blocked(client.invoke(changed), "key_conflict")
        self.assertEqual(client.writes(REQUEST["key"]), ["2"])
        self.assertFalse(client.consumed)
        RESULTS["REQ-004.4/8"] = dict(child_exit=child.returncode, recovered=5,
                                      writes=1, lost_requirements_rejected=True)

    def test_concurrent_and_repeat(self):
        client = self.adapter
        pending, release = Event(), Event()
        first = []

        def wait(key, args):
            pending.set()
            if not release.wait(5):
                raise TimeoutError()
            return client.execute(key, args)

        thread = Thread(target=lambda: first.append(client.invoke(execute=wait)))
        thread.start()
        try:
            self.assertTrue(pending.wait(5))
            self.blocked(client.invoke(), "journal")
        finally:
            release.set()
            thread.join(5)
        self.assertEqual(first[0]["status"], "PASS")
        self.assertEqual(client.invoke()["status"], "RECOVERED")
        self.assertEqual(client.writes(REQUEST["key"]), ["2"])
        self.assertEqual(client.consumed, [2])
        RESULTS["REQ-004.5"] = dict(requests=3, writes=1, consumed=1)

    def test_safe_log(self):
        client = self.adapter

        def lost(key, args):
            client.execute(key, args)
            raise TimeoutError("SECRET-CANARY")

        self.blocked(client.invoke(execute=lost), "transport")
        self.assertEqual(client.invoke()["status"], "RECOVERED")
        raw = self.log.read_text()
        for marker in ("SECRET-CANARY", "backend", "purchase-1", "arguments", "payload"):
            self.assertNotIn(marker, raw)
        events = [json.loads(line)["reason"] for line in raw.splitlines()]
        self.assertEqual(events, ["reserved", "transport", "verified_existing_effect"])
        samples = summarize(self.log)[0]["timed_samples"]
        self.assertEqual(samples, 3)
        RESULTS["REQ-005"] = dict(events=events, observed_samples=samples)
        self.log.write_text(raw.replace("reserved", "tampered"))
        self.blocked(client.invoke(), "journal")
        self.assertEqual(client.writes(REQUEST["key"]), ["2"])

    def test_symlink(self):
        destination = self.adapter.directory / "other"
        destination.write_text("unchanged")
        self.log.symlink_to(destination)
        self.blocked(self.adapter.invoke(), "journal")
        self.assertEqual(destination.read_text(), "unchanged")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--crash"]:
        terminate(sys.argv[2])
        sys.exit(1)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(GuardTests)
    result = unittest.TextTestRunner().run(suite)
    ok = result.wasSuccessful() and not result.skipped and result.testsRun > 0
    print(json.dumps({"scope": "synthetic", "tests": result.testsRun, "observations": RESULTS,
                      "status": "PASS" if ok else "FAIL"}, sort_keys=True))
    sys.exit(0 if ok else 1)
