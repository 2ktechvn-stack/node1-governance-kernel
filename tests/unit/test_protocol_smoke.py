# SPDX-License-Identifier: Apache-2.0
"""Smoke tests for the protocol modules shipped in the wheel."""

import socket
import sys

import pytest

from node1_governance_kernel.protocol import frames, peer


def test_canonical_is_deterministic_and_sorted():
    assert frames.canonical({"b": 1, "a": 2}) == b'{"a":2,"b":1}'


def test_sign_verify_roundtrip_and_tamper():
    key = b"k" * 32
    msg = {"op": "ping", "n": 1}
    sig = frames.sign(key, msg)
    assert frames.verify(key, msg, sig)
    assert not frames.verify(key, {"op": "ping", "n": 2}, sig)
    assert not frames.verify(b"x" * 32, msg, sig)


def test_frame_roundtrip_over_socketpair():
    a, b = socket.socketpair()
    try:
        frames.send_frame(a, {"hello": "world"})
        assert frames.recv_frame(b) == {"hello": "world"}
    finally:
        a.close()
        b.close()


def test_oversized_frame_rejected():
    a, b = socket.socketpair()
    try:
        with pytest.raises(ValueError):
            frames.send_frame(a, {"x": "y" * (frames.MAX_FRAME + 1)})
    finally:
        a.close()
        b.close()


def test_pipelined_second_frame_rejected():
    a, b = socket.socketpair()
    try:
        a.sendall(b'{"a":1}\n{"b":2}\n')
        with pytest.raises(ValueError):
            frames.recv_frame(b)
    finally:
        a.close()
        b.close()


@pytest.mark.skipif(sys.platform in ("linux", "darwin"), reason="supported platform")
def test_peer_identity_unsupported_platform_raises():
    a, b = socket.socketpair()
    try:
        with pytest.raises(peer.PlatformNotSupportedError):
            peer.peer_identity(a)
    finally:
        a.close()
        b.close()


class _ChunkedSock:
    """Fake stream socket: each recv() returns the next queued chunk."""

    def __init__(self, chunks):
        self.chunks = list(chunks)
        self._timeout = 5.0

    def gettimeout(self):
        return self._timeout

    def settimeout(self, t):
        self._timeout = t

    def recv(self, n, flags=0):
        if not self.chunks:
            if self._timeout == 0.0:
                raise BlockingIOError()
            return b""
        chunk = self.chunks[0]
        out = chunk[:n]
        if not (flags & socket.MSG_PEEK):
            self.chunks[0] = chunk[n:]
            if not self.chunks[0]:
                self.chunks.pop(0)
        return out


def test_second_frame_in_separate_chunk_is_rejected():
    sock = _ChunkedSock([b'{"a":1}\n', b'{"b":2}\n'])
    with pytest.raises(ValueError):
        frames.recv_frame(sock)


def test_single_frame_split_across_chunks_is_accepted():
    sock = _ChunkedSock([b'{"a":', b"1}\n"])
    assert frames.recv_frame(sock) == {"a": 1}


def test_recv_frame_rejects_duplicate_keys():
    a, b = socket.socketpair()
    try:
        a.sendall(b'{"op": "x", "op": "y"}\n')
        with pytest.raises(ValueError):
            frames.recv_frame(b)
    finally:
        a.close()
        b.close()


def test_recv_frame_rejects_nan():
    a, b = socket.socketpair()
    try:
        a.sendall(b'{"n": NaN}\n')
        with pytest.raises(ValueError):
            frames.recv_frame(b)
    finally:
        a.close()
        b.close()


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_sender_refuses_non_finite_numbers(bad):
    a, b = socket.socketpair()
    try:
        with pytest.raises(ValueError):
            frames.canonical({"n": bad})
        with pytest.raises(ValueError):
            frames.sign(b"k" * 32, {"n": bad})
        with pytest.raises(ValueError):
            frames.send_frame(a, {"n": bad})
    finally:
        a.close()
        b.close()


def test_everything_sendable_is_receivable():
    a, b = socket.socketpair()
    try:
        msg = {"op": "x", "nested": {"k": [1, 2.5, "é"]}, "t": True, "n": None}
        frames.send_frame(a, msg)
        assert frames.recv_frame(b) == msg
    finally:
        a.close()
        b.close()


def test_deeply_nested_frame_is_value_error_not_crash():
    a, b = socket.socketpair()
    try:
        a.sendall(b"[" * 30000 + b"]" * 30000 + b"\n")
        with pytest.raises(ValueError):
            frames.recv_frame(b)
    finally:
        a.close()
        b.close()


@pytest.mark.parametrize(
    "sig",
    [
        "é",
        "é" * 64,
        "",
        "zz" * 32,
        "A" * 64,
        "a" * 63,
        "a" * 65,
        None,
        123,
        b"a" * 64,
        ["a"] * 64,
    ],
)
def test_verify_returns_false_for_malformed_signature(sig):
    assert frames.verify(b"k" * 32, {"a": 1}, sig) is False


def test_verify_true_for_good_signature_and_false_for_unsignable_message():
    key = b"k" * 32
    sig = frames.sign(key, {"a": 1})
    assert frames.verify(key, {"a": 1}, sig) is True
    assert frames.verify(key, {"a": float("nan")}, sig) is False


@pytest.mark.parametrize("bad", [[], "s", 1, None, True])
def test_canonical_and_send_frame_require_object(bad):
    a, b = socket.socketpair()
    try:
        with pytest.raises(ValueError):
            frames.canonical(bad)
        with pytest.raises(ValueError):
            frames.send_frame(a, bad)
    finally:
        a.close()
        b.close()


def test_deeply_nested_object_on_send_side_is_value_error():
    v = cur = {}
    for _ in range(3000):
        cur["a"] = {}
        cur = cur["a"]
    with pytest.raises(ValueError):
        frames.canonical(v)
    with pytest.raises(ValueError):
        frames.sign(b"k" * 32, v)


def test_recv_frame_invalid_utf8_is_value_error():
    a, b = socket.socketpair()
    try:
        a.sendall(bytes([0x7B, 0xFF, 0xFE, 0x7D, 0x0A]))
        with pytest.raises(ValueError):
            frames.recv_frame(b)
    finally:
        a.close()
        b.close()


@pytest.mark.parametrize(
    "bad",
    [
        {1: "x"},
        {"nested": {1: "x"}},
        {None: "x"},
        {True: "x"},
        {1.5: "x"},
        {"a": (1, 2)},
        {"a": {1, 2}},
        {"a": object()},
        {"a": [{2: "y"}]},
        {"a": b"x"},
    ],
)
def test_non_json_domain_values_are_rejected_consistently(bad):
    a, b = socket.socketpair()
    try:
        for fn in (
            lambda: frames.canonical(bad),
            lambda: frames.sign(b"k" * 32, bad),
            lambda: frames.send_frame(a, bad),
        ):
            with pytest.raises(ValueError):
                fn()
        assert frames.verify(b"k" * 32, bad, "0" * 64) is False
    finally:
        a.close()
        b.close()


def test_int_and_str_keys_do_not_collide():
    assert frames.canonical({"1": "allow"}) == b'{"1":"allow"}'
    with pytest.raises(ValueError):
        frames.canonical({1: "allow"})


def _nest(levels):
    inner = 0
    for _ in range(levels):
        inner = [inner]
    return {"x": inner}


def _max_depth_levels():
    n = 1
    while True:
        try:
            frames.canonical(_nest(n))
        except ValueError:
            return n - 1
        n += 1


def _recv_bytes(data):
    a, b = socket.socketpair()
    try:
        a.sendall(data)
        return frames.recv_frame(b)
    finally:
        a.close()
        b.close()


@pytest.mark.parametrize("literal", ["1e400", "-1e400"])
def test_recv_rejects_overflow_to_infinity(literal):
    with pytest.raises(ValueError):
        _recv_bytes(('{"n":' + literal + "}\n").encode("ascii"))


def test_depth_boundary_is_identical_on_send_and_receive():
    ok = _max_depth_levels()
    assert 40 < ok < 70
    good = frames.canonical(_nest(ok)) + b"\n"
    assert _recv_bytes(good) == _nest(ok)
    bad = b'{"x":' + b"[" * (ok + 1) + b"0" + b"]" * (ok + 1) + b"}\n"
    with pytest.raises(ValueError):
        _recv_bytes(bad)
    with pytest.raises(ValueError):
        frames.canonical(_nest(ok + 1))
