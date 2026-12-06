# SPDX-License-Identifier: Apache-2.0
"""Strict JSON reading: reject duplicate object keys and NaN/Infinity.

Python's json module silently keeps the last of two equal keys and accepts
NaN/Infinity, which are not JSON. Another parser may read the same bytes
differently (a parser differential), so governance documents are read strictly.
Errors are json.JSONDecodeError so callers handle them like any bad JSON.
"""

import json


def _no_duplicates(pairs):
    seen = set()
    for key, _ in pairs:
        if key in seen:
            raise json.JSONDecodeError(f"duplicate key {key!r}", "", 0)
        seen.add(key)
    return dict(pairs)


def _no_constant(name):
    raise json.JSONDecodeError(f"non-standard constant {name}", "", 0)


def loads(text):
    try:
        return json.loads(
            text, object_pairs_hook=_no_duplicates, parse_constant=_no_constant
        )
    except RecursionError:
        # Deep nesting must be a normal parse failure, not a crash.
        raise json.JSONDecodeError("JSON nested too deeply", "", 0) from None


def load(fp):
    return loads(fp.read())
