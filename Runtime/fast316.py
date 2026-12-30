"""Compact postings, exact RGB24 matches and Unicode evidence windows."""
from __future__ import annotations

import hashlib
import math
import sys
from heapq import nlargest
from operator import index
from pathlib import Path
from struct import iter_unpack, Struct, error as StructError
from codecs import utf_32_le_encode
from itertools import starmap
from functools import lru_cache

_SHA256 = "a5338c6c6b8731b15f4db7b319b50811c8082c33895be472c78d7efa43ebdfa0"


def _load():
    if sys.platform == "win32" and sys.maxsize > 2**32:
        try:
            import ctypes as c
            file = Path(__file__).resolve().with_suffix(".dll")
            if file.is_file() and file.stat().st_size <= 65536 and hashlib.sha256(file.read_bytes()).hexdigest() == _SHA256:
                dll = c.CDLL(str(file), winmode=0x800)
                ptr, count = c.c_void_p, c.c_size_t
                dll.probe316.argtypes = ()
                dll.probe316.restype = c.c_int
                dll.rank316.argtypes = (count, ptr, ptr, ptr, count, count, c.c_char_p, ptr, ptr)
                dll.rank316.restype = count
                dll.window316.argtypes = (c.c_char_p, count, ptr, ptr, ptr, count, count, ptr, ptr)
                dll.window316.restype = count
                raw = c.c_char_p
                dll.rank317.argtypes = (count, raw, raw, raw, count, count, raw, ptr, ptr)
                dll.rank317.restype = count
                dll.focus317.argtypes = (raw, count, raw, raw, count, raw, count, count, ptr)
                dll.focus317.restype = count
                dll.focus319.argtypes = dll.focus317.argtypes
                dll.focus319.restype = count
                for fn in (dll.rgb316_sse2, dll.rgb316_avx2):
                    fn.argtypes = (c.c_char_p, count, ptr, count, ptr)
                    fn.restype = None
                return c, dll, ("AVX2" if dll.probe316() else "SSE2")
        except (AttributeError, ImportError, OSError):
            pass
    return None, None, "Python"


_ct, _lib, _backend = _load()


def backend() -> str:
    return _backend if _lib is not None else "Python"


@lru_cache(maxsize=128)
def _formats(k):
    return Struct(f"<{k}Q").pack, Struct(f"<{k}d").pack


@lru_cache(maxsize=128)
def _array_type(element, count):
    return element * count


def _scratch(element, count):
    return _array_type(element, (count + 63) & ~63)()


def _columns(entries, compact=False):
    k = len(entries)
    lengths, weights = _formats(k)
    raw, values = zip(*entries)
    if compact:
        return b"".join(raw), lengths(*map(len, raw)), weights(*values)
    return (_array_type(_ct.c_char_p, k)(*raw),
            lengths(*(len(b) // 4 for b in raw)), weights(*values))


def _rank_py(n, entries, cap, allowed):
    scores = {}
    for raw, weight in entries:
        for (value,) in iter_unpack("<I", raw):
            doc = value & 0x7fffffff
            if 0 < doc <= n and (allowed is None or allowed[doc]):
                scores[doc] = scores.get(doc, 0.) + weight * (1 + (value >> 31))
    return [(d, s) for s, d in nlargest(cap, ((s, d) for d, s in scores.items() if s > 0))]


def rank(n: int, inputs: list[tuple[bytes, float]], cap: int,
         allowed: bytes | None = None) -> list[tuple[int, float]]:
    """One-based documents, high-bit tags score twice. Nonpositive cap means all."""
    n, cap = index(n), index(cap)
    if not 0 <= n <= 0x7fffffff:
        raise ValueError("invalid document count")
    if allowed is not None:
        if type(allowed) is not bytes or len(allowed) != n + 1:
            raise ValueError("expected n+1 immutable mask bytes")
    # Validate and split in one pass. No intermediate (row, weight) tuples
    # and no second traversal to transpose them for the native columns.
    rows, sizes, values = [], [], []
    for raw, weight in inputs:
        if type(raw) is not bytes or (size := len(raw)) & 3:
            raise ValueError("expected packed little-endian uint32 bytes")
        weight = float(weight)
        if not math.isfinite(weight):
            raise ValueError("nonfinite weight")
        if size and weight:
            rows.append(raw)
            sizes.append(size)
            values.append(weight)
    total = sum(sizes) // 4
    limit = min(n, total, cap if cap > 0 else n)
    if not limit:
        return []
    if _lib is None or n > 16_000_000 or n > max(200_000, total * 1024):
        return _rank_py(n, zip(rows, values), limit, allowed)
    scores = _scratch(_ct.c_double, n + 1)
    ids = _scratch(_ct.c_uint32, limit)
    k = len(rows)
    lengths, weights = _formats(k)
    if total <= 65536:
        found = _lib.rank317(n, b"".join(rows), lengths(*sizes), weights(*values),
                             k, limit, allowed, scores, ids)
    else:
        pointers = _array_type(_ct.c_char_p, k)(*rows)
        found = _lib.rank316(n, pointers, lengths(*(size // 4 for size in sizes)),
                             weights(*values), k, limit, allowed, scores, ids)
    return [(d, scores[d]) for d in ids[:found]]


def _match_py(data, keys):
    out = []
    for color in keys:
        needle = color.to_bytes(3, "big")
        pos = data.find(needle)
        while pos >= 0 and pos % 3:
            pos = data.find(needle, pos + 3 - pos % 3)
        out.append(pos // 3)
    return out


def match_many(data: bytes, codes: list[int]) -> list[int]:
    """First aligned RGB24 pixel position per code. Ignore an incomplete tail."""
    if type(data) is not bytes:
        raise TypeError("immutable bytes required")
    keys = list(map(index, codes))
    if any(k < 0 or k > 0xffffff for k in keys):
        raise ValueError("RGB24 code out of range")
    if not keys or _lib is None or len(data) < 768:
        return _match_py(data, keys)
    k = len(keys)
    colors = _array_type(_ct.c_uint32, k)(*keys)
    positions = _array_type(_ct.c_int64, k)()
    fn = _lib.rgb316_avx2 if _backend == "AVX2" else _lib.rgb316_sse2
    fn(data, len(data) // 3, colors, k, positions)
    return positions[:]


def _window_py(text, terms, width):
    last = len(text) - width
    events = {0: 0., last + 1: 0.}
    for token, weight in terms:
        left, right = 0, -2
        pos = text.find(token)
        while pos >= 0:
            start = max(0, pos + len(token) - width)
            if start > right + 1:
                if right >= 0:
                    events[left] = events.get(left, 0.) + weight
                    events[right + 1] = events.get(right + 1, 0.) - weight
                left = start
            right = min(last, pos)
            if right == last:
                break
            pos = text.find(token, pos + 1)
        if right >= 0:
            events[left] = events.get(left, 0.) + weight
            events[right + 1] = events.get(right + 1, 0.) - weight
    best = current = 0.
    begin = span = result = 0
    for end, delta in sorted(events.items()):
        eps = best * 1e-12
        if current > best + eps or (current >= best - eps and end - begin > span):
            best, span, result = current, end - begin, (begin + end - 1) // 2
        begin = end
        current += delta
    return result


def best_window(text: str, needles: dict[str, float], width: int = 360) -> tuple[int, float]:
    """Return Python character start and sum for distinct, fully contained terms.
    Prefer the middle of the longest stretch with identical winning coverage.
    """
    if type(text) is not str:
        raise TypeError("expected text")
    width = min(index(width), len(text))
    if width <= 0:
        return 0, 0.
    terms = []
    for word, weight in needles.items():
        if type(word) is not str:
            raise TypeError("expected text needles")
        w = float(weight)
        if word and len(word) <= width and math.isfinite(w) and w > 0:
            terms.append((word, w))
    if not terms:
        return 0, 0.
    if width == len(text):
        start = 0
    elif _lib is None or len(text) > 8_000_000:
        start = _window_py(text, terms, width)
    else:
        count = len(text) - width + 2
        delta = _scratch(_ct.c_double, count)
        changes = _scratch(_ct.c_ubyte, count)
        encoded = [(term.encode("utf-32-le", "surrogatepass"), w) for term, w in terms]
        start = _lib.window316(text.encode("utf-32-le", "surrogatepass"), len(text),
                               *_columns(encoded), len(encoded), width, delta, changes)
    piece = text[start:start + width]
    score = sum((w for term, w in terms if term in piece), 0.)
    return (start if score else 0), score


_pack_term = Struct("<Qd").pack
_pack_hint = Struct("<IId").pack


def _focus_py(text, terms, hints, width):
    from bisect import bisect_left
    n = len(text)
    last = n - width
    delta = [0.] * (last + 2)
    sentences = [0.] * len(hints)
    matched = False
    for term, weight in terms:
        m = len(term)
        weight = float(weight)
        if not 0 < m <= width or not 0 < weight < 1e100:
            continue
        hits = []
        p = text.find(term)
        while p >= 0:
            hits.append(p)
            p = text.find(term, p + 1)
        if not hits:
            continue
        matched = True
        w = weight * (0.3 + 1.4 / (1. + 0.4 * (len(hits) - 1)))
        left, right = 0, -2
        for p in hits:
            start = max(0, p + m - width)
            if start > right + 1:
                if right >= 0:
                    delta[left] += w
                    delta[right + 1] -= w
                left = start
            right = min(last, p)
            if right == last:
                break
        delta[left] += w
        delta[right + 1] -= w
        for i, (a, b, _) in enumerate(hints):
            j = bisect_left(hits, a)
            if j < len(hits) and hits[j] + m <= b:
                sentences[i] += w
    i = result = span = 0
    current = best = 0.
    while i <= last:
        current += delta[i]
        left = i
        while True:
            delta[i] = current
            i += 1
            if i > last or delta[i] != 0.:
                break
        eps = best * 1e-12
        if current > best + eps or (current >= best - eps and i - left > span):
            best, span, result = current, i - left, (left + i - 1) // 2
    if not matched:
        result = 0
    gap = n + 1
    for s, (a, b, prior) in enumerate(hints):
        if not 0 <= a < b <= n or b - a > width:
            continue
        prior = min(1., max(0., float(prior)))
        bonus = sentences[s] * (0.42 + 0.82 * prior) if matched else prior
        if bonus <= 0:
            continue
        for i in range(max(0, b-width), min(a, last)+1):
            score = delta[i] + bonus
            eps = best * 1e-12
            if score < best - eps:
                continue
            d = abs(2*i + width - a - b)
            if score > best + eps or d < gap or (d == gap and i < result):
                best, gap, result = score, d, i
    return result


def focus(text: str, needles: dict[str, float], hints: list[tuple[int, int, float]],
          width: int = 360) -> int:
    """Select a Unicode excerpt start, balancing distinct terms and one intact sentence.

    Hints are (start, exclusive_end, novelty) with Python offsets and novelty
    in [0,1]. Repeated terms lose weight. Without a match, choose by novelty.
    """
    if type(text) is not str:
        raise TypeError("expected text")
    width = index(width)
    n = len(text)
    if width <= 0 or n <= width:
        return 0
    terms = tuple(needles.items())
    keys = []
    metadata = []
    for term, w in terms:
        if type(term) is not str:
            raise TypeError("expected text needles")
        keys.append(term)
        metadata.append(_pack_term(len(term), w))
    if _lib is None or n > 8_000_000:
        return _focus_py(text, terms, hints, width)
    try:
        spans = b"".join(starmap(_pack_hint, hints))
    except StructError:
        return _focus_py(text, terms, hints, width)
    return _native_focus(utf_32_le_encode(text, "surrogatepass")[0], n,
                         utf_32_le_encode("".join(keys), "surrogatepass")[0], b"".join(metadata),
                         len(terms), spans, width)


def _native_focus(text, n, words, meta, size, spans, width):
    h = len(spans) // 16
    # One double per possible start and sentence, then n uint32 hit positions.
    # Larger queries also use a zeroed table and n uint16 links, never retained.
    slots = n - width + 2 + h + (n + 1)//2
    if size >= 6 and n <= 65535:
        fn = _lib.focus319
        slots += 256 + (n + 3)//4
    else:
        fn = _lib.focus317
    return fn(text, n, words, meta, size, spans, h, width, _scratch(_ct.c_double, slots))

class PreparedFocus:
    """One UTF-32 query pack for all candidate documents, in original term order."""
    __slots__ = ('size', 'words', 'meta', 'needles')

    def __init__(self, weights):
        # Snapshot key order before deriving native lengths and pointers.
        self.needles = terms = dict(weights)
        self.size = len(terms)
        self.words = utf_32_le_encode("".join(terms), "surrogatepass")[0]
        self.meta = b"".join(map(_pack_term, map(str.__len__, terms), terms.values()))

    def select(self, record):
        n = len(record.norm)
        if n <= 360:
            return 0
        if _lib is None or n > 8_000_000 or n != len(record.text):
            return focus(record.norm, self.needles, record.hints if n == len(record.text) else (), 360)
        if record.focus_buffer is None or len(record.focus_buffer[0]) != 4 * n:
            pack = utf_32_le_encode(record.norm, "surrogatepass")[0]
            spans = b"".join(starmap(_pack_hint, record.hints))
            record.focus_buffer = (pack, spans)
        text, spans = record.focus_buffer
        return _native_focus(text, n, self.words, self.meta, self.size, spans, 360)
