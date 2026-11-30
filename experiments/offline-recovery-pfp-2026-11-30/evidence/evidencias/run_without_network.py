import ctypes as c
import errno
import os
import sys

lib = c.CDLL("libseccomp.so.2")
lib.seccomp_init.argtypes = [c.c_uint32]
lib.seccomp_init.restype = c.c_void_p
lib.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
lib.seccomp_rule_add.argtypes = [c.c_void_p, c.c_uint32, c.c_int, c.c_uint]
lib.seccomp_load.argtypes = [c.c_void_p]
lib.seccomp_release.argtypes = [c.c_void_p]
context = lib.seccomp_init(0x7fff0000)
if not context:
    raise RuntimeError("seccomp initialization failed")
try:
    for name in (b"socket", b"socketpair", b"connect", b"bind", b"listen", b"accept", b"accept4", b"sendto", b"sendmsg", b"io_uring_setup"):
        number = lib.seccomp_syscall_resolve_name(name)
        if number < 0 or lib.seccomp_rule_add(context, 0x00050000 | errno.EPERM, number, 0) != 0:
            raise RuntimeError(f"could not disable {name!r}")
    if lib.seccomp_load(context) != 0:
        raise RuntimeError("could not load seccomp")
finally:
    lib.seccomp_release(context)
os.execvp(sys.argv[1], sys.argv[1:])
