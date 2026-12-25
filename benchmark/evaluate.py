"""Targeted regression checks for trusted, pinned packaging snapshots."""
import copy
from dataclasses import fields, is_dataclass
import pickle
import platform
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class TagsCheck(unittest.TestCase):
    def test_platform_dispatch(self):
        from packaging import tags

        cases = {"iPadOS": "ios_platforms", "iOS": "ios_platforms",
                 "Darwin": "mac_platforms", "Linux": "_linux_platforms"}
        for system, function in cases.items():
            with self.subTest(system=system), patch.object(platform, "system", return_value=system):
                with patch.object(tags, function, return_value=iter(["target"])) as called:
                    self.assertEqual(list(tags.platform_tags()), ["target"])
                    called.assert_called_once_with()


class ErrorsCheck(unittest.TestCase):
    def test_delayed_default_and_explicit_metadata(self):
        from packaging.requirements import InvalidRequirement
        from packaging.markers import InvalidMarker

        for error_type in (InvalidRequirement, InvalidMarker):
            with self.subTest(error=error_type.__name__):
                class LocatedError(error_type):
                    def __init__(self):
                        super().__init__("invalid data", source="bad!", span=(3, 4))
                        self.filename = "sample.toml"

                    def __str__(self):
                        return f"{self.filename}: {super().__str__()}"

                error = LocatedError()
                self.assertEqual(str(error), "sample.toml: invalid data")
                self.assertEqual((error.args, error.message, error.source, error.span),
                                 (("invalid data",), "invalid data", "bad!", (3, 4)))
                explicit = error_type("original", message="explicit", source="text", span=(0, 2))
                self.assertEqual((explicit.args, explicit.message, explicit.source, explicit.span),
                                 (("original",), "explicit", "text", (0, 2)))

                class DeferredText:
                    def __str__(self):
                        return self.value

                message = DeferredText()
                error = error_type(message)
                message.value = "ready"
                self.assertIs(error.args[0], message)
                self.assertEqual(error.message, "ready")


class LegacyState:
    def __init__(self, cls, state):
        self.cls, self.state = cls, state

    def __reduce__(self):
        return object.__new__, (self.cls,), self.state


def legacy(value):
    if is_dataclass(value):
        return LegacyState(type(value), {field.name: legacy(getattr(value, field.name))
                                         for field in fields(value)})
    if isinstance(value, (list, tuple)):
        return type(value)(legacy(item) for item in value)
    return value


class PickleCheck(unittest.TestCase):
    def test_legacy_dicts_and_modern_roundtrip(self):
        from packaging.direct_url import DirectUrl, DirInfo
        from packaging.pylock import Pylock

        url = DirectUrl(url="file:///fixture", dir_info=DirInfo(editable=True))
        lock = Pylock.from_dict({
            "lock-version": "1.0", "created-by": "fixture",
            "packages": [{"name": "demo", "directory": {"path": "demo", "editable": True}}],
        })
        for value in (url, lock):
            with self.subTest(cls=type(value).__name__):
                for protocol in (2, pickle.HIGHEST_PROTOCOL):
                    self.assertEqual(pickle.loads(pickle.dumps(value, protocol)), value)
                    self.assertEqual(pickle.loads(pickle.dumps(legacy(value), protocol)), value)
                self.assertEqual(copy.deepcopy(value), value)

    def test_rejects_missing_and_unknown_fields(self):
        from packaging.direct_url import DirectUrl

        current = legacy(DirectUrl(url="file:///fixture"))
        for state in ({"url": "file:///fixture"}, {**current.state, "unknown": None}):
            with self.subTest(keys=sorted(state)), self.assertRaises(TypeError):
                pickle.loads(pickle.dumps(LegacyState(DirectUrl, state)))


if __name__ == "__main__":
    source = Path(sys.argv[1]).resolve() / "src"
    sys.path.insert(0, str(source))
    import packaging
    assert Path(packaging.__file__).resolve().is_relative_to(source)
    case = {"1610": TagsCheck, "1554": ErrorsCheck, "1548": PickleCheck}[sys.argv[2]]
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(case)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
