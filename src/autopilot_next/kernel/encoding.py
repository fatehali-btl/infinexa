"""One way to write a value as text, so that equal values have equal text and equal fingerprints."""

import hashlib
import json


def encode(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()
