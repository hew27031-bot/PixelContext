"""PXB1. Big-endian header, PXL1 tag pixels, seek table, body RGB24, digest.

Header fields are magic, vocabulary fingerprint, characters, tag pixels and
block count. Each table entry records exclusive character and pixel ends,
incoming language and block digest. A single block omits the table. SHA-256
truncated to 128 bits protects the metadata (also the body for one block).
Random reads check metadata and touched blocks. Full reads check all blocks.
"""
from __future__ import annotations

from array import array
from bisect import bisect_right
from collections import OrderedDict
from hashlib import sha256
from struct import Struct, iter_unpack
from sys import getsizeof
from threading import RLock

import lingua314 as px

MAGIC = b'PXB1'
PIN = px.PIN
BLOCK_CHARS = 384
CACHE_LIMIT = 4 * 1024**2
_HEAD = Struct('>4s16sIHH')
_ROW = Struct('>IIH16s')
_END = Struct('>II')
_PIN = bytes.fromhex(PIN)[:16]
_MAX_BLOCKS = (px.MAX_RAW + BLOCK_CHARS - 1) // BLOCK_CHARS
_MAX_SIZE = _HEAD.size + 16 + 3 * px.MAX_PIXELS + _MAX_BLOCKS * _ROW.size


def _check(ok):
    if not ok:
        raise ValueError('PXB1 数据损坏、超限或词库不匹配。')


def _digest(data):
    return sha256(data).digest()[:16]


def _token(code, bank):
    if code <= 0x10ffff:
        _check(not 0xd800 <= code <= 0xdfff)
        return chr(code)
    if px.UNIVERSAL <= code < px.UNIVERSAL + len(px._COMMON):
        return px._COMMON[code - px.UNIVERSAL]
    word = bank.get(code)
    _check(word is not None)
    return word


def encode(text: str, lang='auto', tags=()) -> bytes:
    _check(px._size(text) <= px.MAX_RAW)
    _check(type(tags) in (list, tuple) and len(tags) <= px.MAX_TAGS)
    labels = array('I')
    for tag in tags:
        labels.extend(px.tag_codes(tag))
    _check(len(set(tags)) == len(tags))
    # Tokenize only once, across all boundaries. Even a scoped sentence
    # crossing a nominal boundary retains exactly its original RGB value.
    units = array('I', px._units(text, lang))
    _check(len(units) + len(labels) <= px.MAX_PIXELS)
    points = []
    if len(text) > BLOCK_CHARS:
        incoming = units[0] - px.SWITCH
        chars = start = 0
        for end, code in enumerate(units, 1):
            if code >= px.SWITCH:
                active = code - px.SWITCH
                bank = px._bank(px._LANGS[active])[1]
                continue
            chars += 1 if code <= 0x10ffff else len(_token(code, bank))
            if chars - start >= BLOCK_CHARS or chars == len(text):
                points.append((chars, end, incoming))
                start, incoming = chars, active
    payload = memoryview(px._pack(units))
    del units
    meta = bytearray(_HEAD.pack(MAGIC, _PIN, len(text), len(labels), len(points) or 1))
    meta.extend(px._pack(labels))
    if len(points) > 1:
        pos = 0
        for chars, end, lang_id in points:
            meta.extend(_ROW.pack(chars, end, lang_id, _digest(payload[pos:3 * end])))
            pos = 3 * end
    checksum = sha256(meta)
    if len(points) <= 1:
        checksum.update(payload)
    return b''.join((meta, payload, checksum.digest()[:16]))


def _tags(raw):
    result = []
    digits = None
    for high, low in iter_unpack('>BH', raw):
        code = high << 16 | low
        if px.TAG <= code < px.TAG + len(px._TAGS):
            _check(digits != 0 and len(result) < px.MAX_TAGS)
            result.append(px._TAGS[code - px.TAG])
            digits = None
        elif code == px.NUMBER:
            _check(result and digits is None)
            digits = 0
        else:
            _check(digits is not None and digits < 32 and 48 <= code <= 57)
            result[-1] += chr(code)
            digits += 1
    _check(digits != 0 and len(result) == len(set(result)))
    return result


_cache = OrderedDict()
_lock = RLock()
_used = _hits = _misses = _evictions = 0


def clear_cache():
    global _used, _hits, _misses, _evictions
    with _lock:
        _cache.clear()
        _used = _hits = _misses = _evictions = 0


def cache_info() -> dict:
    with _lock:
        return dict(entries=len(_cache), hits=_hits, misses=_misses, bytes=_used,
                    max_bytes=CACHE_LIMIT, evictions=_evictions, block_chars=BLOCK_CHARS)


def _decode_block(data, lang_id, chars):
    bank = px._bank(px._LANGS[lang_id])[1]
    parts = []
    size = 0
    for high, low in iter_unpack('>BH', data):
        code = high << 16 | low
        if code >= px.SWITCH:
            lang_id = code - px.SWITCH
            _check(lang_id < len(px._LANGS))
            bank = px._bank(px._LANGS[lang_id])[1]
        elif code<=0x10ffff and not 0xd800<=code<=0xdfff:
            parts.append(chr(code))
            size+=1
        else:
            word = _token(code, bank)
            size += len(word)
            _check(size <= chars)
            parts.append(word)
    _check(size == chars)
    text = ''.join(parts)
    return text, lang_id, len(text.encode())


def _cached(key, data, lang_id, chars):
    global _used, _hits, _misses, _evictions
    with _lock:
        if key in _cache:
            _hits += 1
            _cache.move_to_end(key)
            return _cache[key][0]
        _misses += 1
    result = _decode_block(data, lang_id, chars)
    # Include a conservative allowance for keys, tuples and LRU bookkeeping.
    # No references to the source bytes or memoryviews survive this call.
    cost = getsizeof(result[0]) + 512
    with _lock:
        if key not in _cache and cost <= CACHE_LIMIT:
            while _used + cost > CACHE_LIMIT:
                _used -= _cache.popitem(last=False)[1][1]
                _evictions += 1
            _cache[key] = (result, cost)
            _used += cost
    return result


class _Frame:
    def __init__(self, blob):
        _check(type(blob) is bytes and _HEAD.size + 19 <= len(blob) <= _MAX_SIZE)
        magic, pin, self.size, ntags, self.count = _HEAD.unpack_from(blob)
        _check(magic == MAGIC and pin == _PIN and self.size <= px.MAX_RAW)
        _check(1 <= self.count <= max(1, (self.size + BLOCK_CHARS - 1) // BLOCK_CHARS))
        _check(ntags <= 34 * px.MAX_TAGS)
        raw = memoryview(blob)
        pos = _HEAD.size + 3 * ntags
        end = pos + (self.count * _ROW.size if self.count > 1 else 0)
        self.table = raw[pos:end]
        self.body = raw[end:-16]
        self.key = blob[-16:]
        limit = min(px.MAX_PIXELS - ntags, 2 * self.size + 1)
        _check(3 <= len(self.body) <= 3 * limit and len(self.body) % 3 == 0)
        _check(_digest(raw[:end] if self.count > 1 else raw[:-16]) == self.key)
        self.labels = _tags(raw[_HEAD.size:pos])
        if self.count > 1:
            _check(self.ends(self.count - 1) == (self.size, len(self.body) // 3))

    def ends(self, i):
        return _END.unpack_from(self.table, i * _ROW.size)

    def block(self, i):
        if i == 0:
            initial = int.from_bytes(self.body[:3], 'big') - px.SWITCH
            _check(0 <= initial < len(px._LANGS))
        if self.count == 1:
            first, last, lang_id, data = 0, self.size, initial, self.body
        else:
            first, begin = self.ends(i - 1) if i else (0, 0)
            last, end, lang_id, checksum = _ROW.unpack_from(self.table, i * _ROW.size)
            _check(first < last <= self.size and begin < end <= len(self.body) // 3)
            _check(i == self.count - 1 or (last < self.size and last - first >= BLOCK_CHARS))
            _check(lang_id < len(px._LANGS) and (i or lang_id == initial))
            data = self.body[3 * begin:3 * end]
            _check(_digest(data) == checksum)
        _check(last - first < BLOCK_CHARS + 1024 and len(data) <= 3 * (2 * (last - first) + 1))
        return first, last, lang_id, data


def read(blob: bytes, start=0, stop=None) -> str:
    """Read a Python character slice. No UTF-8 or grapheme normalization."""
    return _read_frame(_Frame(blob),start,stop)


def _read_frame(frame,start=0,stop=None):
    start, stop, _ = slice(start, stop).indices(frame.size)
    if start >= stop and frame.size:
        return ''
    i = (bisect_right(range(frame.count), start, key=lambda j: frame.ends(j)[0])
         if frame.count > 1 else 0)
    parts = []
    previous = None
    total = 0
    while True:
        _check(i < frame.count)
        first, last, lang_id, data = frame.block(i)
        _check(first <= start and (previous is None or previous == lang_id))
        # Integrity verification precedes every lookup, including hot reads.
        text, previous, size = _cached((frame.key, i), data, lang_id, last - first)
        total += size
        _check(total <= px.MAX_RAW)
        parts.append(text[start - first:stop - first])
        if last >= stop:
            return ''.join(parts)
        start = last
        i += 1


def decode(blob: bytes) -> str:
    return read(blob)


def tags(blob: bytes) -> list[str]:
    return _Frame(blob).labels


def length(blob: bytes) -> int:
    return _Frame(blob).size


def rgb(blob: bytes) -> bytes:
    """Return the literal PXL1 body including switches, excluding tag pixels."""
    frame = _Frame(blob)
    for i in range(frame.count):
        frame.block(i)
    return bytes(frame.body)
