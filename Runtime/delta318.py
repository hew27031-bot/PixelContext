"""Publish bounded PXB1 append batches to the current process after SQLite commits.

The database is authoritative. No reader lock is held while SQLite writes.
Only a snapshot matching the transaction's starting version can be patched,
and only if this commit accounts for the entire file change.
"""
from array import array
import packed315


def generation(path):
    """SQLite file change counter, for a checked regular rollback-journal DB."""
    with open(path, 'rb', buffering=0) as db:
        db.seek(24)
        raw = db.read(4)
    if len(raw) != 4:
        raise ValueError('Truncated SQLite header')
    return int.from_bytes(raw, 'big')


class Append(packed315.Writer):
    """Keep the exact term weights submitted to the normal posting writer."""

    def __init__(self):
        self.before = None
        self.rows = []
        self.refs = 0

    def begin(self, db, path):
        super().__init__(db)
        import search316 as engine
        state = engine._STATE
        if not state or state[1] != path or state[2] is None:
            return
        # BEGIN IMMEDIATE excludes other writers until our transaction ends.
        # Never wait for engine._LOCK here while holding a database lock.
        key, _, snap, stamp = state
        try:
            if (engine._stamp(path, key[1]) == stamp and stamp is not None
                    and generation(path) == snap.generation
                    and db.execute('PRAGMA journal_mode').fetchone()[0] == 'delete'
                    and not db.execute("SELECT 1 FROM sqlite_schema WHERE type='trigger' LIMIT 1").fetchone()):
                self.before = state
        except (OSError, ValueError):
            pass

    def add(self, seq, terms):
        super().add(seq, terms)
        if self.before is None:
            return
        self.refs += len(terms)
        if (len(self.rows) >= 32 or self.refs > 32768
                or seq != self.before[2].n + len(self.rows) + 1):
            self.before = None
            return
        import library314 as lib
        row = self.db.execute(
            f'SELECT seq,{lib._COLUMNS},bin,subject,revision FROM records WHERE seq=?',
            (seq,)).fetchone()
        # Superseding a prior decision changes visibility and potentially
        # every index derived from that decision. Rebuild on the next read.
        if (row['state'] == 'active' and row['revision'] and
                self.db.execute("SELECT 1 FROM records WHERE subject=? AND seq<? "
                                "AND state='active' LIMIT 1", (row['subject'], seq)).fetchone()):
            self.before = None
            return
        self.rows.append((row, terms))


def _extend(engine, snap, pending):
    count = len(pending.rows)
    size = sum(row['bytes'] for row, _ in pending.rows)
    if (snap.n + count > engine.MAX_DOC or snap.size + size > engine.MAX_BODY
            or snap.refs + pending.refs > engine.MAX_REFS):
        raise engine.Capacity
    masks = {role: bytearray(mask) for role, mask in snap.allow.items()}
    for mask in masks.values():
        mask.extend(bytes(count))
    for row, terms in pending.rows:
        doc = row['seq']
        # Cold snapshots retain postings even for archived records. Visibility
        # is enforced by the masks before ranking, including the all-role mask.
        hit = doc.to_bytes(4, 'little')
        tagged = (doc | 0x80000000).to_bytes(4, 'little')
        for key, weight in terms.items():
            snap.post[key] = snap.post.get(key, b'') + (tagged if weight == 2 else hit)
            if len(snap.post) > engine.MAX_TERMS:
                raise engine.Capacity
        if row['state'] != 'active':
            continue
        item = engine.Record(row)
        snap.docs[doc] = item
        masks[None][doc] = 1
        if row['role'] in masks:
            masks[row['role']][doc] = 1
        anchor = array('I', [doc]).tobytes()
        for name in engine._anchors(item.norm):
            if name in snap.anchor or len(snap.anchor) < 190000:
                snap.anchor[name] = snap.anchor.get(name, b'') + anchor
        # Boilerplate frequency is only a focus hint. Use neutral weights
        # for new passages until the next full prepare reconciles frequencies.
        if len(item.text) > 360:
            engine._routes({doc: item})
        snap.events.add(doc, item)
    snap.n += count
    snap.size += size
    snap.refs += pending.refs
    snap.allow = {role: bytes(mask) for role, mask in masks.items()}
    snap.cache.clear()


def finish(path, pending):
    """Drop stale views on any uncertainty. Never replay a committed write."""
    import search316 as engine
    engine.binary.clear_cache()
    with engine._LOCK:
        state = engine._STATE
        if not state or state[1] != path:
            return
        engine._STATE = None
        if pending is None or pending.before is not state:
            engine._COUNTER['invalidations'] += 1
            return
        key, _, snap, before = state
        try:
            after = engine._stamp(path, key[1])
            if (after is None or before[:2] != after[:2] or before[5:] != after[5:]
                    or after[4] > engine.MAX_FILE):
                raise engine.Capacity
            version = generation(path)
            if version != (snap.generation + bool(pending.rows)) & 0xffffffff:
                raise ValueError('Intervening SQLite commit')
            if pending.rows:
                _extend(engine, snap, pending)
            if engine._stamp(path, key[1]) != after or generation(path) != version:
                raise ValueError('SQLite changed during publication')
            snap.generation = version
            engine._STATE = key, path, snap, after
            engine._COUNTER['delta_appends'] += len(pending.rows)
        except Exception:
            # Publication is optional. SQLite has committed successfully and
            # the partially modified snapshot is detached from every reader.
            engine._COUNTER['invalidations'] += 1
