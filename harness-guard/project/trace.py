"""Minimal dependency extracted from the Harness V4 trace module."""
import re

SHA256 = re.compile(r"[0-9a-f]{64}")

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")

def need(condition, message):
    if not condition:
        raise ValueError(message)

def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f"Повторяющийся ключ: {key}")
        result[key] = value
    return result
