"""Takes every right away from the program that is about to become the agent."""

import ctypes
import os
import struct

_NO_NEW_RIGHTS, _DROP_FROM_BOUND, _DUMPABLE = 38, 24, 4
_SECCOMP, _SET_FILTER, _LOG_REFUSALS = 277, 1, 2
_LAST_CAPABILITY = 63

_ARM64 = 0xC00000B7
_LOAD, _IF_EQUAL, _IF_ANY_BIT, _RETURN = 0x20, 0x15, 0x45, 0x06
_NUMBER, _MACHINE = 0, 4
_FIRST_ARGUMENT, _SECOND_ARGUMENT, _THIRD_ARGUMENT = 16, 24, 32
_AND = 0x54
_ALLOW, _KILL = 0x7FFF0000, 0x80000000
_FORBIDDEN, _DOES_NOT_EXIST = 0x00050000 | 1, 0x00050000 | 38

_SOCKET, _CLONE, _CLONE3 = 198, 220, 435
_PACKET_FAMILY, _VSOCK_FAMILY, _NETLINK_FAMILY = 17, 40, 16
_SOCKET_KIND, _RAW = 0xF, 3
_PING, _PING6 = 1, 58
_NEW_NAMESPACES = 0x7E020000
# Numbers for arm64. Nothing here is needed to build or test software.
_CALLS = {
    "mount": 40, "umount2": 39, "pivot_root": 41, "chroot": 51, "acct": 89,
    "unshare": 97, "setns": 268, "kexec_load": 104, "kexec_file_load": 294,
    "init_module": 105, "finit_module": 273, "delete_module": 106,
    "clock_settime": 112, "settimeofday": 170, "reboot": 142,
    "add_key": 217, "request_key": 218, "keyctl": 219, "swapon": 224,
    "perf_event_open": 241, "open_by_handle_at": 265, "bpf": 280, "userfaultfd": 282,
    "io_uring_setup": 425, "io_uring_enter": 426, "io_uring_register": 427,
    "open_tree": 428, "move_mount": 429, "fsopen": 430, "fsconfig": 431,
    "fsmount": 432, "fspick": 433, "mount_setattr": 442,
}

CALL_NAMES = {number: name for name, number in _CALLS.items()}
CALL_NAMES |= {_SOCKET: "socket", _CLONE: "clone"}

_libc = ctypes.CDLL(None, use_errno=True)


def drop_rights(user: int) -> None:
    """Becomes this user for good, with no right left and none to be had."""
    for capability in range(_LAST_CAPABILITY + 1):
        # The kernel knows fewer of them, and says so with an error.
        _libc.prctl(_DROP_FROM_BOUND, capability, 0, 0, 0)
    os.setgroups([])
    os.setresgid(user, user, user)
    os.setresuid(user, user, user)
    _control(_NO_NEW_RIGHTS, 1)
    _control(_DUMPABLE, 0)
    with open("/proc/self/status") as status:
        sets = [line.split() for line in status if line.startswith("Cap")]
    if any(int(value, 16) for _, value in sets):
        raise PermissionError(f"rights are left: {sets}")


def forbid_calls() -> None:
    """No namespaces, mounts, raw packets, ping or vsock, for it and its children.

    The kernel writes each refusal to its own log, where the guard reads it.
    """
    program = [(_LOAD, 0, 0, _MACHINE), (_IF_EQUAL, 1, 0, _ARM64), (_RETURN, 0, 0, _KILL)]
    program.append((_LOAD, 0, 0, _NUMBER))
    for number in _CALLS.values():
        program += [(_IF_EQUAL, 0, 1, number), (_RETURN, 0, 0, _FORBIDDEN)]
    # The C library goes back to the older call, whose flags can be read here.
    program += [(_IF_EQUAL, 0, 1, _CLONE3), (_RETURN, 0, 0, _DOES_NOT_EXIST)]
    program += [
        (_IF_EQUAL, 0, 4, _CLONE),
        (_LOAD, 0, 0, _FIRST_ARGUMENT),
        (_IF_ANY_BIT, 0, 1, _NEW_NAMESPACES),
        (_RETURN, 0, 0, _FORBIDDEN),
        (_RETURN, 0, 0, _ALLOW),
        (_IF_EQUAL, 1, 0, _SOCKET),
        (_RETURN, 0, 0, _ALLOW),
        (_LOAD, 0, 0, _FIRST_ARGUMENT),
        (_IF_EQUAL, 8, 0, _PACKET_FAMILY),
        (_IF_EQUAL, 7, 0, _VSOCK_FAMILY),
        # Raw is the normal kind for this family, and harmless without rights.
        (_IF_EQUAL, 7, 0, _NETLINK_FAMILY),
        (_LOAD, 0, 0, _SECOND_ARGUMENT),
        (_AND, 0, 0, _SOCKET_KIND),
        (_IF_EQUAL, 3, 0, _RAW),
        (_LOAD, 0, 0, _THIRD_ARGUMENT),
        (_IF_EQUAL, 1, 0, _PING),
        (_IF_EQUAL, 0, 1, _PING6),
        (_RETURN, 0, 0, _FORBIDDEN),
        (_RETURN, 0, 0, _ALLOW),
    ]
    code = b"".join(struct.pack("=HBBI", *step) for step in program)
    steps = ctypes.create_string_buffer(code, len(code))
    header = struct.pack("=HxxxxxxQ", len(program), ctypes.addressof(steps))
    holder = ctypes.create_string_buffer(header, len(header))
    if _libc.syscall(_SECCOMP, _SET_FILTER, _LOG_REFUSALS, holder) != 0:
        raise OSError(ctypes.get_errno(), "seccomp")


def _control(option: int, value: int) -> None:
    if _libc.prctl(option, ctypes.c_ulong(value), 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), f"prctl {option}")
