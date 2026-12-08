#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Length-bounded newline-delimited JSON frames with directional HMAC.

Every IPC message between broker, governance, and agent is a single JSON
object terminated by newline, capped at MAX_FRAME bytes. Optional HMAC
signing provides integrity verification between trust principals.
"""

import hashlib
import hmac
import json
import math
import re
import socket
import time

from node1_governance_kernel import strict_json

MAX_FRAME = 65536


_SIG_RE = re.compile(r"[0-9a-f]{64}")


MAX_DEPTH = 64


def _check_json_domain(value) -> None:
    """Reject anything json.dumps would silently coerce (non-str keys, tuples,
    sets, custom objects) or choke on (deep nesting). Iterative, no recursion."""
    stack = [(value, 1)]
    while stack:
        item, depth = stack.pop()
        if depth > MAX_DEPTH:
            raise ValueError("JSON nested too deeply")
        if isinstance(item, dict):
            for key, child in item.items():
                if not isinstance(key, str):
                    raise ValueError("object keys must be strings")  # noqa: TRY004 - callers rely on ValueError
                stack.append((child, depth + 1))
        elif isinstance(item, list):
            stack.extend((child, depth + 1) for child in item)
        elif isinstance(item, float):
            if not math.isfinite(item):
                raise ValueError("non-finite number")
        elif item is None or isinstance(item, (str, bool, int)):
            continue
        else:
            raise ValueError(f"unsupported JSON value type: {type(item).__name__}")


def canonical(value: dict) -> bytes:
    """Deterministic JSON serialization for signing.

    Only the JSON domain is accepted (object with string keys, list, str, int,
    finite float, bool, None); anything else raises ValueError instead of being
    silently coerced, so signed bytes always mean what the caller passed.
    """
    if not isinstance(value, dict):
        raise ValueError("object required")  # noqa: TRY004 - callers rely on ValueError
    _check_json_domain(value)
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("ascii")
    except RecursionError:
        raise ValueError("JSON nested too deeply") from None


def sign(key: bytes, value: dict) -> str:
    """HMAC-SHA256 of canonical JSON."""
    return hmac.new(key, canonical(value), hashlib.sha256).hexdigest()


def verify(key: bytes, value: dict, signature: str) -> bool:
    """Constant-time HMAC verification."""
    # The signature is peer-supplied: accept only 64 lowercase hex characters.
    if not isinstance(signature, str) or not _SIG_RE.fullmatch(signature):
        return False
    try:
        expected = sign(key, value)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(bytes.fromhex(expected), bytes.fromhex(signature))


def send_frame(sock, value: dict) -> None:
    """Send a single JSON frame over a socket."""
    payload = canonical(value) + b"\n"
    if len(payload) > MAX_FRAME:
        raise ValueError("frame too large")
    sock.sendall(payload)


RECV_TIMEOUT = 5.0


def recv_frame(sock) -> dict:
    """Receive a single JSON frame from a socket.

    Enforces one-frame-per-connection-turn: after parsing the first
    newline-terminated object, any pipelined data raises ValueError.
    A 5-second timeout prevents connection starvation from slow peers.

    Any exception raised here (ValueError, TimeoutError, EOFError) leaves the
    connection in an undefined state: the caller must close the socket and must
    not reuse it.
    """
    prev_timeout = sock.gettimeout()
    deadline = time.monotonic() + RECV_TIMEOUT
    data = bytearray()
    try:
        while True:
            timeout_left = deadline - time.monotonic()
            if timeout_left <= 0:
                raise TimeoutError("frame reception timed out")
            sock.settimeout(timeout_left)
            remaining = MAX_FRAME + 1 - len(data)
            chunk = sock.recv(min(4096, remaining))
            if not chunk:
                raise EOFError("peer closed")
            data.extend(chunk)
            if len(data) > MAX_FRAME:
                raise ValueError("frame too large")
            if b"\n" in data:
                line, rest = bytes(data).split(b"\n", 1)
                if rest:
                    raise ValueError("multiple/pipelined frames forbidden")
                # A second frame may already be queued in a separate chunk.
                sock.settimeout(0.0)
                try:
                    if sock.recv(1, socket.MSG_PEEK):
                        raise ValueError("multiple/pipelined frames forbidden")
                except (BlockingIOError, TimeoutError):
                    pass
                try:
                    text = line.decode("utf-8")
                except UnicodeDecodeError:
                    raise ValueError("frame is not valid UTF-8") from None
                value = strict_json.loads(text)
                if not isinstance(value, dict):
                    raise ValueError("object required")
                # Same domain and depth limit as the send side (e.g. 1e400 -> inf).
                _check_json_domain(value)
                return value
    finally:
        sock.settimeout(prev_timeout)
