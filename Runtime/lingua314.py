"""PXL1. An RGB stream, independent of the PXF1 and PXA1 readers.

24 header pixels = PXL1, SHA-256 of fixed vocabulary, number of following
pixels (uint32 BE), SHA-256 of prefix + payload. A tag may be followed by
NUMBER and 1..32 ASCII decimal pixels. One or more language runs follow.
A switch emits no bytes and selects the local word and sentence banks.
All Unicode scalar values map directly to their own RGB even outside a
dictionary. Zero padding after the declared payload has no text meaning.
"""
from __future__ import annotations

from array import array
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import sys
import zlib

from PIL import Image
import registry22
import zhterms314 as zh

MAX_RAW = 12 * 1024**2
MAX_PNG = 64 * 1024**2
MAX_RUNS = 4096                 # explicit input segments, not automatic switches
MAX_TAGS = 64
# Alternating ASCII and two-byte scripts can require four RGBs per three
# UTF-8 bytes (two switch pixels plus two scalars).
MAX_PIXELS = MAX_RAW * 4 // 3 + MAX_RUNS + MAX_TAGS * 34 + 24 + 4096
MAGIC = b'PXL1'
HEAD = struct.Struct('>4s32sI32s')
UNIVERSAL, WORD, SENTENCE = 0x120000, 0x400000, 0x500000
TAG, NUMBER, SWITCH = 0x600000, 0x700000, 0xE00000
_TABLE_PIN = '1d2102137ad093d35479845d49e8d1a80ef486ce07441fa4ab85edff634ee6ee'
_SIG = b'\x89PNG\r\n\x1a\n'
_BAD = 'PXL1 像素流损坏、超限或使用了未知词库。'


def _check(ok, reason=_BAD):
    if not ok:
        raise ValueError(reason)


def _load():
    data = (Path(__file__).parent / 'Character' / 'data' / 'tables-v1.json').read_bytes()
    _check(sha256(data).hexdigest() == _TABLE_PIN)
    rows = json.loads(data)
    _check(all(i == r['id'] for i, r in enumerate(rows)))
    return {r['code']: tuple(r['terms']) for r in rows}


_TABLES = _load()
_LANGS = tuple(_TABLES)
_SWITCHES = {lang: SWITCH + i for i, lang in enumerate(_LANGS)}
_COMMON = tuple(dict.fromkeys("""
AI bug API GPT ChatGPT OpenAI Codex PixelContext RGB PNG CPU GPU RAM SSD USB
HTTP HTTPS URL HTML CSS XML CSV JSON SQL PDF UTF-8 Java JavaScript TypeScript
Python Git GitHub GitLab Docker Linux Windows macOS Android iOS CLI GUI UI UX
SDK IDE VSCode WiFi TCP IP DNS FTP SSH VPN SSL TLS JWT REST RPC MCP LLM OCR
VR AR 3D 2D CAD FPS GB MB KB TB GHz MHz Hz kg km mm cm ms ok OK Yes No
yes no hello Hello world World Hi hi Thanks thanks please Please sorry Sorry
Bug BUG debug code data file app game test fix update download upload email
chat online offline token tokens prompt model error server client database
software hardware version input output text image video audio memory internet
""".split()))
_SHARED = {t: UNIVERSAL + i for i, t in enumerate(_COMMON)}
_TAGS = tuple(dict.fromkeys(('项目', '重要', '最新', '决定', '编号') + zh.TAGS))
_TAG_ID = {t: TAG + i for i, t in enumerate(_TAGS)}
_TAG_PATTERN = re.compile(r'(.+?)([0-9]{1,32})\Z')
# Stable examples of scoped words. Equal color numbers do not imply translation.
_ZH = ('项目', '预算', '负责人', '时间', '中文') + zh.WORDS
_EN = ('project', 'owner', 'budget', 'time', 'English') + tuple(
    t for t in registry22.WORDS if t.isascii() and t.isalpha())
_EN_SENTENCES = ('Hello, world!', 'How are you?', 'Thank you.', 'Good morning.') + tuple(
    t for t in registry22.WORDS[:400] if t.isascii() and t.endswith(('.', '!', '?')))
_check(len(_TAGS) <= 0x80000 and all(isinstance(t, str) and 0 < len(t) <= 1024 for t in _TAGS))


def _fingerprint():
    # registry22 and the Character tables are pinned independently. Bind the
    # actual ordered Chinese data and all local additions to the same image.
    h = sha256(MAGIC + bytes.fromhex(_TABLE_PIN + registry22.PIN))
    for items in (_COMMON, _TAGS, _ZH, zh.SENTENCES, _EN, _EN_SENTENCES):
        h.update(json.dumps(items, ensure_ascii=False, separators=(',', ':')).encode())
    return h.digest()


PIN = 'bf6290fc9826424b0b3f3537222aafc2b9d07649815688f7788897147b00af9f'
_REGISTRY = bytes.fromhex(PIN)
_check(_fingerprint() == _REGISTRY, 'PXL1 固定词库已改变，请恢复原版词库。')


def _rgb(n):
    return f'#{n:06X}'


def languages() -> dict:
    """ISO codes (including und) in frozen switch order."""
    return {k: _rgb(v) for k, v in _SWITCHES.items()}


def tag_list() -> list[str]:
    return list(_TAGS)


def _language(lang):
    _check(isinstance(lang, str) and lang in _TABLES, '未知语言编号。')
    return lang


@lru_cache(maxsize=len(_LANGS))
def _bank(lang):
    extras, sentences = (), ()
    if lang == 'zh':
        extras, sentences = _ZH, zh.SENTENCES
    elif lang == 'en':
        extras, sentences = _EN, _EN_SENTENCES
    forward, reverse = {}, {}
    for base, terms in ((SENTENCE, sentences), (WORD, extras + _TABLES[lang])):
        for term in terms:
            _check(type(term) is str and 0 < len(term) <= 1024)
            if (len(term) == 1 or term in _SHARED or term in forward or
                    term.isascii() and not any(map(str.isalpha, term))):
                continue
            code = base
            base += 1
            forward[term] = code
            reverse[code] = term
    _check(len(sentences) <= 0x80000 and len(extras) + len(_TABLES[lang]) <= 0x100000)
    trie = {}
    for term, code in forward.items():
        node = trie
        for ch in term:
            node = node.setdefault(ch, {})
        node[None] = code
    return forward, reverse, trie


def tag_codes(tag: str) -> list[int]:
    """Fixed tag color and optional NUMBER plus literal digits."""
    _check(type(tag) is str and 0 < len(tag) <= 1056, '无效的固定标签。')
    if tag in _TAG_ID:
        return [_TAG_ID[tag]]
    m = _TAG_PATTERN.fullmatch(tag)
    _check(m and m[1] in _TAG_ID, '标签必须来自固定标签表，可附加 1 至 32 位数字。')
    return [_TAG_ID[m[1]], NUMBER, *map(ord, m[2])]


def codebook(term: str, lang='zh') -> dict:
    """Look up a single unit. Tag colors are separate from lexical colors."""
    _check(type(term) is str)
    if lang == 'auto':
        lang = _initial(term)
    _language(lang)
    out = dict(found=False, term=term, lang=lang, switch=_rgb(_SWITCHES[lang]))
    if not term or len(term) > 1056:
        return out
    if term in _TAG_ID:
        out['tag_rgb'] = _rgb(_TAG_ID[term])
    if len(term) == 1:
        code = ord(term)
        _check(not 0xD800 <= code <= 0xDFFF)
        kind = 'digit' if '0' <= term <= '9' else 'letter' if term.isascii() and term.isalpha() else 'scalar'
    elif term in _SHARED:
        code, kind = _SHARED[term], 'universal'
    else:
        code = _bank(lang)[0].get(term)
        if code is not None:
            kind = 'sentence' if code >= SENTENCE else 'word'
        else:
            try:
                seq = tag_codes(term)
            except ValueError:
                return out
            code, kind = seq[0], 'tag'
            out['pixels'] = list(map(_rgb, seq))
    return dict(out, found=True, kind=kind, code=code, rgb=_rgb(code),
                universal=code < WORD)


# Auto mode uses script cues. Ambiguous Latin and Han text defaults to English
# and Chinese respectively. encode_parts can select any exact table by ID.
_HAN = re.compile(r'[\u2e80-\u2fdf\u3007\u3100-\u312f\u31a0-\u31bf\u3400-\u9fff'
                  r'\uf900-\ufaff\U00020000-\U0003ffff]')
_SCRIPT = re.compile(r'([A-Za-z]+)|([\u3040-\u30ff]+)|([\uac00-\ud7af]+)|'
                     r'([\u0400-\u052f]+)|([\u0600-\u06ff]+)|([\u0900-\u097f]+)|'
                     r'([\u0590-\u05ff]+)|([\u0e00-\u0e7f]+)|([\u0370-\u03ff]+)')
_HINTS = ('en', 'ja', 'ko', 'ru', 'ar', 'hi', 'he', 'th', 'el')
_EN_COMMON = re.compile('(?:' + '|'.join(map(re.escape, sorted(_COMMON, key=len, reverse=True))) +
                        r')(?![a-zA-Z0-9_])')


def _initial(text):
    first = _SCRIPT.search(text)
    han = _HAN.search(text)
    if han and (not first or han.start() < first.start() or _EN_COMMON.match(text, first.start())):
        return 'zh'
    return _HINTS[first.lastindex-1] if first else 'und'


def _units(text, lang):
    auto = lang == 'auto'
    if auto:
        lang = _initial(text)
    yield _SWITCHES[_language(lang)]
    trie = _bank(lang)[2]
    n = len(text)
    i = run_end = 0
    while i < n:
        c = text[i]
        common = None
        if i >= run_end:
            # Whole technical words are universal and do not interrupt a run.
            if c.isascii() and c.isalnum():
                common = _EN_COMMON.match(text, i)
            if auto and not common:
                hint = _SCRIPT.match(text, i)
                target = lang
                if hint:
                    target = _HINTS[hint.lastindex-1]
                    run_end = hint.end()
                elif _HAN.match(c):
                    target = 'zh'
                if target != lang:
                    lang = target
                    trie = _bank(lang)[2]
                    yield _SWITCHES[lang]
        node = trie.get(c)
        j = end = i + 1
        code = ord(c)
        while node is not None:
            if None in node:
                code, end = node[None], j
            if j == n:
                break
            node = node.get(text[j])
            j += 1
        if common and common.end() >= end:
            code, end = _SHARED[common[0]], common.end()
        yield code
        i = end


def _size(text):
    _check(type(text) is str and len(text) <= MAX_RAW, '正文必须是 12 MiB 以内的字符串。')
    return len(text.encode('utf-8'))


def codes(text: str, lang='auto') -> list[int]:
    """Return the literal body pixels, including all language switches."""
    _check(_size(text) <= MAX_RAW)
    return list(_units(text, lang))


def _pack(values):
    if sys.byteorder == 'little':
        values.byteswap()
    data = bytearray(memoryview(values).cast('B'))
    del data[::4]
    return data


def _chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(data, zlib.crc32(kind)))


def _png(data):
    count = len(data) // 3
    height = (count + 4095) // 4096
    width = (count + height - 1) // height
    stride = 3 * width
    data.extend(bytes(stride * height - len(data)))
    header = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    compressor = zlib.compressobj(6)
    rows = [compressor.compress(b'\0' + data[i:i+stride]) for i in range(0, len(data), stride)]
    rows.append(compressor.flush())
    return _SIG + _chunk(b'IHDR', header) + _chunk(b'IDAT', b''.join(rows)) + _chunk(b'IEND', b'')


def encode_parts(parts, tags=()) -> bytes:
    """Encode ordered (language, text) segments, without adding separators."""
    _check(type(tags) in (tuple, list) and len(tags) <= MAX_TAGS)
    values = array('I')
    seen = set()
    for tag in tags:
        values.extend(tag_codes(tag))
        _check(tag not in seen, '标签重复。')
        seen.add(tag)
    total = runs = 0
    for lang, text in parts:
        runs += 1
        total += _size(text)
        _check(runs <= MAX_RUNS and total <= MAX_RAW)
        values.extend(_units(text, lang))
    _check(runs and len(values) + HEAD.size//3 <= MAX_PIXELS)
    prefix = MAGIC + _REGISTRY + struct.pack('>I', len(values))
    payload = _pack(values)
    del values
    h = sha256(prefix)
    h.update(payload)
    return _png(bytearray(prefix + h.digest()) + payload)


def encode(text: str, lang='auto', tags=()) -> bytes:
    return encode_parts(((lang, text),), tags)


def _payload(png):
    _check(type(png) is bytes and 57 <= len(png) <= MAX_PNG and png[:8] == _SIG)
    width, height = struct.unpack_from('>II', png, 16)
    _check(png[8:16] == b'\0\0\0\rIHDR' and 0 < width <= 16384 and 0 < height <= 16384
           and 25 <= width*height <= MAX_PIXELS and png[24:26] == b'\x08\x02')
    # The closed PXL1 profile allows only the RGB raster.
    p = 33
    while png[p+4:p+8] == b'IDAT':
        p += 12 + int.from_bytes(png[p:p+4], 'big')
    _check(p > 33 and p == len(png)-12 and png[p:] == _chunk(b'IEND', b''))
    try:
        with Image.open(BytesIO(png), formats=['PNG']) as im:
            im.verify()
        with Image.open(BytesIO(png), formats=['PNG']) as im:
            data = im.tobytes()
    except (SyntaxError, OSError, ValueError, struct.error, OverflowError) as exc:
        raise ValueError(_BAD) from exc
    magic, registry, count, digest = HEAD.unpack_from(data)
    end = HEAD.size + 3 * count
    _check(magic == MAGIC and registry == _REGISTRY and count and end <= len(data)
           and len(data) - end < 3 * width and not any(data[end:]))
    payload = memoryview(data)[HEAD.size:end]
    h = sha256(data[:HEAD.size - len(digest)])
    h.update(payload)
    _check(h.digest() == digest)
    return payload, width, height


def unpack(png: bytes) -> tuple[str, dict]:
    """Verify once and return the original text and its checked metadata."""
    payload, width, height = _payload(png)
    tags, langs = [], {}
    counter = Counter(switches=0, words=0, sentences=0, scalars=0, universal=0)
    reverse = None
    data = bytearray()
    digits = None
    for r, g, b in struct.iter_unpack('BBB', payload):
        code = (r << 16) | (g << 8) | b
        if SWITCH <= code < SWITCH + len(_LANGS):
            _check(digits != '')
            lang = _LANGS[code - SWITCH]
            langs[lang] = None
            reverse = _bank(lang)[1]
            counter['switches'] += 1
            continue
        if reverse is None:
            if TAG <= code < TAG + len(_TAGS):
                _check(digits != '' and len(tags) < MAX_TAGS)
                tags.append(_TAGS[code - TAG])
                digits = None
            elif code == NUMBER:
                _check(tags and digits is None)
                digits = ''
            else:
                _check(digits is not None and len(digits) < 32 and 48 <= code <= 57)
                digits += chr(code)
                tags[-1] += chr(code)
            continue
        if code <= 0x10ffff:
            _check(not 0xd800 <= code <= 0xdfff)
            token = chr(code)
            counter['scalars'] += 1
        elif UNIVERSAL <= code < UNIVERSAL + len(_COMMON):
            token = _COMMON[code - UNIVERSAL]
            counter['universal'] += 1
        else:
            _check(code in reverse)
            token = reverse[code]
            counter['sentences' if code >= SENTENCE else 'words'] += 1
        data.extend(token.encode())
        _check(len(data) <= MAX_RAW)
    _check(reverse is not None and len(set(tags)) == len(tags))
    counter['tag_pixels'] = len(payload)//3 - sum(counter.values())
    counter['tags'] = len(tags)
    info = dict(format='PXL1', registry=PIN, languages=list(langs), tags=tags,
                counts=dict(counter), pixels=len(payload)//3, width=width, height=height,
                input_bytes=len(data), png_bytes=len(png), sha256=sha256(data).hexdigest(),
                integrity=True)
    return data.decode(), info


def decode(png: bytes) -> str:
    return unpack(png)[0]


def inspect(png: bytes) -> dict:
    """Return JSON-safe counts and original text digest only after full validation."""
    return unpack(png)[1]
