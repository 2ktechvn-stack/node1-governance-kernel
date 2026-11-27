#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Cross-platform Unix peer credential extraction.

Linux:   SO_PEERCRED (pid, uid, gid) + SO_PEERSEC
macOS:   LOCAL_PEERCRED (pid, uid, gid via struct xucred)
Windows: PlatformNotSupportedError — daemon requires Linux/WSL2 or macOS.

Fields that cannot be determined are returned as None (never 0,
which is a valid privileged identity on Unix).
"""

import socket
import struct
import sys


class PlatformNotSupportedError(OSError):
    """Raised when peer credential extraction is not supported on this OS."""


def peer_identity(
    conn: socket.socket,
) -> tuple[int | None, int, int | None, str]:
    """Extract (pid, uid, gid, selinux_label) from a Unix socket peer.

    Returns (pid, uid, gid, label) where:
    - pid may be None when the OS does not expose it
    - gid may be None when the OS does not expose it
    - label may be empty if SO_PEERSEC is not available

    Raises PlatformNotSupportedError on Windows and other unsupported platforms.
    Raises OSError if credential extraction fails.
    """
    platform = sys.platform

    if platform == "linux":
        return _peer_identity_linux(conn)
    elif platform == "darwin":
        return _peer_identity_darwin(conn)
    else:
        raise PlatformNotSupportedError(
            f"Peer credential extraction not supported on {platform}. "
            "The governance daemon requires Linux, WSL2, or macOS. "
            "The CLI validator works on all platforms."
        )


def _peer_identity_linux(conn: socket.socket) -> tuple:
    SO_PEERCRED = getattr(socket, "SO_PEERCRED", 17)
    PEERCRED_FMT = "iII"  # pid_t, uid_t, gid_t
    cred = conn.getsockopt(
        socket.SOL_SOCKET, SO_PEERCRED, struct.calcsize(PEERCRED_FMT)
    )
    pid, uid, gid = struct.unpack(PEERCRED_FMT, cred)

    label = ""
    SO_PEERSEC = getattr(socket, "SO_PEERSEC", 31)
    try:
        raw = conn.getsockopt(socket.SOL_SOCKET, SO_PEERSEC, 256)
        label = raw.rstrip(b"\x00").decode("utf-8", errors="replace")
    except OSError:
        pass

    return pid, uid, gid, label


_XUCRED_VERSION = 0
_NGROUPS_MAX = 16
# struct xucred: u_int cr_version, uid_t cr_uid, short cr_ngroups, gid_t cr_groups[16]
_XUCRED_FMT = f"IIh{_NGROUPS_MAX}I"


def _peer_identity_darwin(conn: socket.socket) -> tuple:
    LOCAL_PEERCRED = 0x001

    try:
        buf_size = struct.calcsize(_XUCRED_FMT)
        cred = conn.getsockopt(0, LOCAL_PEERCRED, buf_size)
    except OSError as e:
        raise OSError(f"LOCAL_PEERCRED failed: {e}") from e

    header = struct.unpack_from("IIh", cred)
    version, uid, ngroups = header

    if version != _XUCRED_VERSION:
        raise OSError(
            f"Unsupported xucred version {version} (expected {_XUCRED_VERSION})"
        )

    gid: int | None = None
    if ngroups > 0:
        # cr_groups starts after padding: use the full format's layout
        gid_offset = struct.calcsize(_XUCRED_FMT) - _NGROUPS_MAX * struct.calcsize("I")
        gid = struct.unpack_from("I", cred, gid_offset)[0]

    pid: int | None = None
    try:
        raw_pid = conn.getsockopt(0, 0x002, 4)  # LOCAL_PEERPID
        pid = struct.unpack(
            "i",
            raw_pid if isinstance(raw_pid, bytes) else raw_pid.to_bytes(4, "little"),
        )[0]
    except (OSError, struct.error):
        pass

    return pid, uid, gid, ""
