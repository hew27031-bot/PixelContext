"""Find exact 0xRRGGBB codes in packed RGB24. Offsets and results count pixels.

Negative starts clamp to zero. An incomplete trailing pixel is ignored.
"""
from __future__ import annotations

import hashlib
import sys
from operator import index
from pathlib import Path

_SHA256 = "5534ff05e98e09727ce6c351edeabdf22485949d4cf7ee984a8df90399db0c82"


def _load():
    if sys.platform == "win32" and sys.maxsize > 2**32:
        try:
            import ctypes as ct
            dll = Path(__file__).resolve().with_suffix(".dll")
            if dll.is_file() and dll.stat().st_size <= 65536 and hashlib.sha256(dll.read_bytes()).hexdigest() == _SHA256:
                lib = ct.CDLL(str(dll), winmode=0x800)  # System32 only for dependencies
                probe = lib.scan315_avx2_supported
                probe.argtypes = ()
                probe.restype = ct.c_int
                for f in (lib.scan315_sse2, lib.scan315_avx2):
                    f.argtypes = (ct.c_char_p, ct.c_int64, ct.c_uint32, ct.c_int64)
                    f.restype = ct.c_int64
                if probe():
                    return lib, lib.scan315_avx2, "AVX2"
                return lib, lib.scan315_sse2, "SSE2"
        except (AttributeError, ImportError, OSError):
            pass
    return None, None, "bytes.find"


_lib, _native, _backend = _load()


def backend() -> str:
    return _backend


def _args(data, code, start):
    if type(data) is not bytes:
        raise TypeError("immutable bytes required")
    code = index(code)
    if not 0 <= code <= 0xFFFFFF:
        raise ValueError("RGB24 code out of range")
    return code, max(0, index(start))


def _scalar(data, code, start):
    key = code.to_bytes(3, "big")
    pos = data.find(key, start * 3)
    while pos >= 0 and pos % 3:
        pos = data.find(key, pos + 3 - pos % 3)
    return pos // 3


def scalar_find(data: bytes, code: int, start=0) -> int:
    code, start = _args(data, code, start)
    return _scalar(data, code, start)


def find(data: bytes, code: int, start=0) -> int:
    code, start = _args(data, code, start)
    if _native is None or len(data) - start * 3 < 768:
        return _scalar(data, code, start)
    return _native(data, len(data), code, start)
