"""Per-project capture preferences, bilingual extracts and explicit local attachments.

Callers must check the complete original against privacy rules before select().
Attachment switches affect new imports only. We never discover paths in message text.
"""
from contextlib import contextmanager
import hashlib
from itertools import chain, islice
import os
from pathlib import Path
import re
import sqlite3
from threading import RLock
import uuid

import desktop314 as desk


DEFAULTS = dict(level=5, images=False, videos=False, search=3)
IMAGES = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp'}
VIDEOS = {'.mp4', '.mov', '.m4v', '.webm', '.mkv', '.avi'}
IMAGE_LIMIT = 32 << 20
VIDEO_LIMIT = 512 << 20
PROJECT_LIMIT = 2 << 30
RECORD_LIMIT = 16
_CHUNK = 256 << 10


def _check(key, value):
    if key in ('images', 'videos'):
        if type(value) is not bool:
            raise ValueError('开关须为布尔值 / Expected a boolean switch.')
    elif type(value) is not int or not 1 <= value <= 5:
        raise ValueError('档位须为 1–5 的整数 / Expected an integer from 1 to 5.')
    return value


def _folder(root, project):
    local = desk.local(project, directories=True)
    key = hashlib.sha256(os.path.normcase(str(local)).encode()).hexdigest()[:32]
    return desk.inside(Path(root) / 'capture' / key)


_db_lock = RLock()

@contextmanager
def _store(folder, *, write=False):
    # A peer closing the final connection may unlink the journal between
    # lstat and final-path verification. Serialize the short metadata step.
    with _db_lock, _connection(folder,write=write) as con:
        yield con

@contextmanager
def _connection(folder, *, write=False):
    if write:
        desk.directory(folder)
    db = desk.inside(folder / 'capture.sqlite3')
    if not write and not db.exists():
        yield None
        return
    for suffix in ('-wal', '-shm', '-journal'):
        desk.inside(str(db) + suffix)
    uri = db.as_uri() + ('?mode=rwc' if write else '?mode=ro')
    con = desk.sql_memory(sqlite3.connect(uri, uri=True, timeout=10))
    try:
        con.execute('PRAGMA trusted_schema=OFF')
        con.execute('PRAGMA foreign_keys=ON')
        if write:
            con.execute('PRAGMA secure_delete=ON')
            con.execute('BEGIN IMMEDIATE')
            con.execute('CREATE TABLE IF NOT EXISTS prefs (id INTEGER PRIMARY KEY, '
                        'level INTEGER, images INTEGER, videos INTEGER, search INTEGER)')
            con.execute('CREATE TABLE IF NOT EXISTS files (digest TEXT PRIMARY KEY, '
                        'leaf TEXT UNIQUE, size INTEGER, kind TEXT)')
            con.execute('CREATE TABLE IF NOT EXISTS links (record TEXT, digest TEXT '
                        'REFERENCES files(digest), name TEXT, PRIMARY KEY(record,digest))')
            con.execute('CREATE INDEX IF NOT EXISTS shared ON links(digest)')
        yield con
        con.commit()
    finally:
        con.close()


def _read(con):
    if con is not None:
        row = con.execute('SELECT level,images,videos,search FROM prefs WHERE id=1').fetchone()
        if row:
            if not all(type(v) is int and v in (0, 1) for v in row[1:3]):
                raise ValueError('无效的保存设置 / Invalid capture settings.')
            return dict(level=_check('level', row[0]), images=bool(row[1]),
                        videos=bool(row[2]), search=_check('search', row[3]))
    return DEFAULTS.copy()


def settings(root, project):
    with _store(_folder(root, project)) as con:
        return _read(con)


def configure(root, project, *, level=None, images=None, videos=None, search=None):
    updates = dict(level=level, images=images, videos=videos, search=search)
    changes = {k: _check(k, v) for k, v in updates.items() if v is not None}
    if not changes:
        return settings(root, project)
    with _store(_folder(root, project), write=True) as con:
        values = _read(con)
        values.update(changes)
        con.execute('INSERT OR REPLACE INTO prefs VALUES (1,:level,:images,:videos,:search)', values)
        return values


# Character limits, short-message thresholds and target proportions. No tokens
# are generated. Keeping slices in source order also preserves revision order.
_DETAIL = {1: (192, 112, .12), 2: (600, 200, .30),
           3: (1800, 320, .55), 4: (6000, 480, .82)}
_DECISION = re.compile(
    r'最终|确定|确认|决定|定为|敲定|定稿|批准|采用|改为|改成|改用|改到|换成|更正|修正|更新为|调整为|取消|替换|作废|撤销|不再|最新|以此为准|'
    r'\b(?:final(?:ly)?|decided?|decision|approved?|confirmed?|revised?|latest|'
    r'correction|corrected|updated?|changed?|instead|replace[ds]?|cancel(?:led|ed)?|'
    r'supersedes?|no longer|now use)\b', re.I)
_TASK = re.compile(
    r'必须|不得|不要|不能|禁止|仅限|保留|目标|限制|预算|截止|负责人|下一步|待办|需要|偏好|'
    r'\b(?:must|never|do not|only|keep|require[ds]?|goal|constraint|budget|deadline|'
    r'owner|next steps?|pending|todo|prefer|limit|avoid)\b', re.I)
_BREAK = re.compile(r'[。！？；\n]|[.!?;](?=\s|$)')
_WORD = re.compile(r'\s+')


def _window(text, pos, width, context):
    """Return an exact slice around a cue without attaching unrelated sentences."""
    n = len(text)
    if pos == n:
        # Skip trailing punctuation when locating the start of the final sentence.
        pos = len(text.rstrip(' \r\n\t。！？；.!?;'))
        a, b = max(0, n - width), n
    else:
        a = max(0, min(pos - width // 3, n - width))
        b = 0
    for match in _BREAK.finditer(text, a, min(pos, a + 24) if context else pos):
        a = match.end()
    if not b:
        limit = min(n, a + width)
        start = max(pos, limit - 32) if context else pos
        end = _BREAK.search(text, start, limit)
        b = end.end() if end else limit
    # Trim clipped English words only if there is a nearby safe boundary.
    if a and text[a-1:a+1].isascii() and text[a-1:a+1].isalnum():
        space = _WORD.search(text, a, min(pos, a + 18))
        if space:
            a = space.end()
    if b < n and text[b-1:b+1].isascii() and text[b-1:b+1].isalnum():
        for match in _WORD.finditer(text, max(pos + 12, b - 18), b):
            b = match.start()
    return a, b


def select(text, level, role='user'):
    """Take source excerpts. Role is kept by the caller, never rewritten here."""
    if not isinstance(text, str):
        raise TypeError('需要文本 / Expected text.')
    if _check('level', level) == 5:
        return text
    cap, floor, fraction = _DETAIL[level]
    n = len(text)
    if n <= floor:
        return text
    budget = min(cap, max(floor, int(n * fraction)))
    gap = '\n[…已省略…]\n' if re.search('[\u3400-\u9fff]', text) else '\n[... omitted ...]\n'
    # Place the latest revision and constraint ahead of the older mentions.
    # Include a tail anchor even if the final instruction has no keyword.
    edits = [m.start() for m in _DECISION.finditer(text)]
    tasks = [m.start() for m in _TASK.finditer(text)]
    # A terse "This replaces X" can refer to the preceding decision. Keep
    # neighboring changes together before adding unrelated background.
    near = [p for p in reversed(edits) if edits[-1] - p <= 115]
    related = [p for p in tasks if edits and abs(edits[-1] - p) <= 90]
    anchors = chain(near, related, tasks[-1:], (n, 0), reversed(edits), reversed(tasks))
    spans = []
    used = 0
    for pos, context in chain(((p, False) for p in anchors),
                              ((p, True) for p in range(n - 1, 0, -96))):
        room = budget - used - 2 * len(gap)
        if room < 18:
            break
        if not context and any(a <= pos < b or pos == b == n for a, b in spans):
            continue
        # Favor complete sentences. For a very long unbroken line retain
        # some lead-in and the value following the decision keyword.
        a, b = _window(text, pos, min(room, 160), context)
        if b <= a or not text[a:b].strip():
            continue
        merged = []
        for lo, hi in sorted(spans + [(a, b)]):
            if merged and lo <= merged[-1][1] + len(gap):
                merged[-1] = (merged[-1][0], max(hi, merged[-1][1]))
            else:
                merged.append((lo, hi))
        cost = sum(hi - lo for lo, hi in merged) + len(gap) * (
            len(merged) - 1 + (merged[0][0] > 0) + (merged[-1][1] < n))
        if cost <= budget:
            spans, used = merged, cost
    if not spans:
        return text[:budget-len(gap)] + gap
    parts = [text[a:b] for a, b in spans]
    if spans[0][0]:
        parts.insert(0, '')
    if spans[-1][1] < n:
        parts.append('')
    return gap.join(parts)


def _signature(ext, head, size):
    """Container checks only. Never run a decoder or open an external player."""
    if ext == '.png':
        return (head.startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR') and size >= 45
                and all(int.from_bytes(head[p:p+4], 'big') for p in (16, 20)))
    if ext in ('.jpg', '.jpeg'):
        return head.startswith(b'\xff\xd8\xff') and size >= 12
    if ext == '.gif':
        return head.startswith((b'GIF87a', b'GIF89a')) and size >= 14
    if ext == '.bmp':
        return head.startswith(b'BM') and int.from_bytes(head[2:6], 'little') == size and size >= 26
    if ext in ('.webp', '.avi'):
        tag = b'WEBP' if ext == '.webp' else b'AVI '
        return head.startswith(b'RIFF') and head[8:12] == tag and size >= 20
    if ext in ('.mp4', '.m4v', '.mov'):
        # Check the major brand as images (HEIF/AVIF) can also have ftyp.
        brand = head[8:12]
        return (head[4:8] == b'ftyp' and 16 <= int.from_bytes(head[:4], 'big') <= size
                and brand in (b'isom', b'iso2', b'iso4', b'iso5', b'iso6', b'avc1',
                              b'mp41', b'mp42', b'M4V ', b'qt  ', b'dash', b'MSNV'))
    if ext in ('.webm', '.mkv'):
        return (head.startswith(b'\x1aE\xdf\xa3') and
                (b'webm' if ext == '.webm' else b'matroska') in head[:4096])
    return False


def _id(record_id):
    if type(record_id) not in (str, int) or not 1 <= len(str(record_id).strip()) <= 1024:
        raise ValueError('记录编号无效 / Invalid record ID.')
    return hashlib.sha256(str(record_id).encode()).hexdigest()


def _owned(folder, leaf, kind):
    if (not re.fullmatch(r'[0-9a-f]{32}\.[a-z0-9]{3,4}', leaf) or
            Path(leaf).suffix not in {'image': IMAGES, 'video': VIDEOS}.get(kind, ())):
        raise ValueError('附件名称无效 / Invalid attachment name.')
    return desk.inside(folder / leaf)


def _stream(path, output=None):
    """Check the actual opened file and bound every read, even if it grows."""
    before = path.lstat()
    ext = path.suffix.lower()
    size = before.st_size
    limit = IMAGE_LIMIT if ext in IMAGES else VIDEO_LIMIT
    # Offline placeholders must not initiate a fetch when opened.
    if (not 0 < size <= limit or before.st_nlink != 1 or
            getattr(before, 'st_file_attributes', 0) & (0x1000 | 0x40000 | 0x400000)):
        raise ValueError('文件大小或位置无效 / Invalid file size or location.')
    digest = hashlib.sha256()
    with path.open('rb') as source:
        opened = os.fstat(source.fileno())
        if not os.path.samestat(before, opened) or opened.st_nlink != 1:
            raise ValueError('文件已更改 / File changed.')
        total = 0
        tail = b''
        while True:
            block = source.read(min(_CHUNK, size - total + 1))
            if not block:
                break
            if not total and not _signature(ext, block, size):
                raise ValueError('文件类型不符 / File type mismatch.')
            total += len(block)
            if total > size:
                raise ValueError('文件已更改 / File changed.')
            digest.update(block)
            tail = (tail + block[-12:])[-12:]
            if output is not None:
                output.write(block)
        if total != size or before.st_mtime_ns != os.fstat(source.fileno()).st_mtime_ns:
            raise ValueError('文件已更改 / File changed.')
        if ext == '.png' and tail != b'\x00\x00\x00\x00IEND\xaeB\x60\x82':
            raise ValueError('图片不完整 / Incomplete image.')
    return digest.hexdigest(), size


def _attach(folder, record, source, kind):
    digest, size = _stream(desk.local(source))
    created = None
    try:
        with _store(folder, write=True) as con:
            if not _read(con)[kind + 's']:
                return
            if con.execute('SELECT count(*) FROM links WHERE record=?', (record,)).fetchone()[0] >= RECORD_LIMIT:
                return
            row = con.execute('SELECT leaf,size,kind FROM files WHERE digest=?', (digest,)).fetchone()
            if row:
                if row[1:] != (size, kind) or _stream(_owned(folder, row[0], kind)) != (digest, size):
                    return
            else:
                used = con.execute('SELECT coalesce(sum(size),0) FROM files').fetchone()[0]
                if used + size > PROJECT_LIMIT:
                    return
                leaf = uuid.uuid4().hex + source.suffix.lower()
                dest = _owned(folder, leaf, kind)
                with dest.open('xb') as output:
                    created = dest
                    if _stream(desk.local(source), output) != (digest, size):
                        raise ValueError('文件已更改 / File changed.')
                    output.flush()
                    os.fsync(output.fileno())
                con.execute('INSERT INTO files VALUES (?,?,?,?)', (digest, leaf, size, kind))
            con.execute('INSERT OR IGNORE INTO links VALUES (?,?,?)', (record, digest, source.name))
    except BaseException:
        if created is not None:
            desk.inside(created).unlink(missing_ok=True)
        raise
    return digest


def media(root, project, paths, *, record_id):
    """Import only enumerated local files. Invalid and disabled inputs are skipped."""
    record = _id(record_id)
    prefs = settings(root, project)
    if not (prefs['images'] or prefs['videos']) or not paths:
        return []
    if isinstance(paths, (str, os.PathLike)):
        paths = (paths,)
    folder = _folder(root, project)
    imported, seen = set(), set()
    for raw in islice(paths, RECORD_LIMIT * 4):
        if len(imported) >= RECORD_LIMIT:
            break
        if not isinstance(raw, (str, os.PathLike)):
            continue
        try:
            source = Path(raw)
            if source in seen:
                continue
            seen.add(source)
            ext = source.suffix.lower()
            if ext in IMAGES and prefs['images']:
                kind = 'image'
            elif ext in VIDEOS and prefs['videos']:
                kind = 'video'
            else:
                continue
            digest = _attach(folder, record, source, kind)
            if digest:
                imported.add(digest)
        except (OSError, ValueError):
            continue
    return [item for item in list_media(root, project, record_id) if item['sha256'] in imported]


def list_media(root, project, record_id):
    record = _id(record_id)
    folder = _folder(root, project)
    result = []
    with _store(folder) as con:
        if con is not None:
            rows = con.execute('SELECT kind,name,leaf,size,digest FROM links JOIN files USING(digest) '
                               'WHERE record=? ORDER BY links.rowid', (record,))
            for kind, name, leaf, size, digest in rows:
                path = _owned(folder, leaf, kind)
                if path.is_file() and path.stat().st_size == size:
                    result.append(dict(kind=kind, name=name, path=str(path), bytes=size, sha256=digest))
    return result


def media_stats(root, project):
    with _store(_folder(root, project)) as con:
        result = dict(images=0, videos=0, bytes=0, files=0, references=0)
        if con is not None:
            result['references'] = con.execute('SELECT count(*) FROM links').fetchone()[0]
            for kind, count, total in con.execute('SELECT kind,count(*),sum(size) FROM files GROUP BY kind'):
                result[kind + 's'] = count
                result['files'] += count
                result['bytes'] += total
        return result


def purge_media(root, project, record_id):
    """Drop this record's links. Never unlink a source, another copy or a replaced file."""
    folder = _folder(root, project)
    record = _id(record_id)
    if not desk.inside(folder / 'capture.sqlite3').exists():
        return
    with _store(folder, write=True) as con:
        rows = con.execute('SELECT digest,leaf,size,kind FROM links JOIN files USING(digest) '
                           'WHERE record=?', (record,)).fetchall()
        con.execute('DELETE FROM links WHERE record=?', (record,))
        for digest, leaf, size, kind in rows:
            if con.execute('SELECT 1 FROM links WHERE digest=?', (digest,)).fetchone():
                continue
            path = _owned(folder, leaf, kind)
            if path.exists():
                try:
                    unchanged = _stream(path) == (digest, size)
                except ValueError:
                    unchanged = False
                if unchanged:
                    desk.inside(path).unlink()
            con.execute('DELETE FROM files WHERE digest=?', (digest,))
