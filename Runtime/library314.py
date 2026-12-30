"""Desktop-only project library. 3.19 uses PXB1 bodies and paged sparse/bitmap postings."""
from contextlib import closing, contextmanager
import hashlib
import heapq
import os
from pathlib import Path
import re
import sqlite3
import time
import unicodedata
import uuid

import desktop314
import delta318
import binary315 as binpx, packed315 as packed, meaning315 as meaning, scan315
import lingua314
from zhterms314 import WORDS


_SCHEMA = """
CREATE TABLE IF NOT EXISTS records(
    seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, event BLOB UNIQUE,
    created INTEGER NOT NULL, role TEXT NOT NULL, lang TEXT NOT NULL,
    level INTEGER NOT NULL, state TEXT NOT NULL,
    subject BLOB, revision INTEGER NOT NULL, bin BLOB NOT NULL, route BLOB NOT NULL);
CREATE INDEX IF NOT EXISTS subject_index ON records(subject) WHERE subject IS NOT NULL;
CREATE TABLE IF NOT EXISTS postings(
    term INTEGER, page INTEGER, hits BLOB NOT NULL, tags BLOB NOT NULL,
    PRIMARY KEY(term,page)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS posting_pages ON postings(page);
"""
_COLUMNS = "id,created,role,lang,level,state,length(bin) AS bytes"


def _digest(value):
    return hashlib.sha256(value.encode('utf-8')).digest()


def project_id(project):
    return _digest(os.path.normcase(str(Path(project).expanduser().resolve()))).hex()


@contextmanager
def _open(root, project, *, write=False, append=None):
    folder = desktop314.inside(Path(root) / 'library319')
    path = desktop314.inside(folder / (project_id(project) + '.sqlite3'))
    for suffix in ('-journal', '-shm', '-wal'):
        desktop314.inside(str(path) + suffix)
    if write:
        desktop314.directory(folder)
    elif not path.exists():
        yield None
        return
    uri = path.as_uri() + ('?mode=rwc' if write else '?mode=ro')
    committed = False
    try:
        with closing(sqlite3.connect(uri, timeout=15, uri=True)) as db:
            desktop314.sql_memory(db)
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('PRAGMA secure_delete=ON')
            if write:
                db.executescript(_SCHEMA)
            with db:
                if append is not None:
                    db.execute('BEGIN IMMEDIATE')
                    append.begin(db, str(path))
                yield db
        committed = True
    finally:
        if write:
            # Windows can defer mtime changes until the writing handle closes.
            delta318.finish(str(path), append if committed else None)


def _level(n):
    if n not in range(1, 6) or type(n) is not int:
        raise ValueError('level must be an integer from 1 to 5')
    return n


def _norm(s):
    return unicodedata.normalize('NFKC', s).casefold()


# Within-language associations only. These are query cues, never wire IDs.
_GROUPS = (
    '经费 预算 费用 花费 金额 成本 价钱 价格 报价 开销 多少钱 花了多少',
    '上限 限额 最多 封顶 不超过', '数量 个数 总数 一共 多少个',
    '负责人 负责 牵头 主持 经办 对接人 经手 谁管 负责人选 主管',
    '地点 地址 场地 位置 会场 会址 举办地 在哪 哪里 哪儿',
    '房间 会议室 会场 大厅 场馆', '时间 何时 几点 什么时候 日期 哪天 几号',
    '截止 截止日期 截止时间 期限 最晚 到期 死线 交付 交稿 交差',
    '通过 审批 批准 获批 同意 采纳 确认 敲定 定下 确定 决定 拍板 定稿 选定',
    '变更 修改 换成 改为 改成 调整 更新 更正 改到 推迟 延期',
    '代号 名称 名字 叫什么 命名 称呼', '目标 目的 宗旨 意图',
    '主色 配色 颜色 色彩 色调 主题色 主色调', '偏好 喜欢 偏爱 习惯 首选',
    '进度 状态 进展 做到 完成 情况', '任务 待办 事项 下一步 要做 尚未完成',
    '记忆 记住 记得 保存 存储 记录 归档', '检索 查找 搜索 查询 查询词 调取 召回',
    '路径 目录 文件夹 存放 存在 放在 存到', '文档 文件 资料 材料',
    '对话 聊天 会话 谈话', '附件 附档', '摘要 总结 概括 提要',
    '约束 要求 规则 限制 规定', '版本 版号 发行版', '上线 发布 发版 上架',
    '故障 错误 报错 异常 问题', '原因 理由 为何 为什么', '展示 显示 呈现',
    '集合 集结 碰头 见面 会合 汇合', '出发 启程 动身', '车辆 汽车 用车',
    'budget cost expense price fee amount cap', 'owner lead responsible manager assigned',
    'location venue place where room', 'deadline date due when time delivery',
    'colour color shade palette', 'approve approved decided confirmed chosen selected',
    'change changed updated revised replaced', 'release build version', 'task todo pending',
)
_ALIASES = {}
for _group in _GROUPS:
    for _word in _group.split():
        _ALIASES.setdefault(_word, set()).update(_group.split())

_CJK = r'\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af\u3040-\u30ff\u0e00-\u0e7f'
_RUN = re.compile(rf'[{_CJK}]+|[^\W_{_CJK}]+|[^\w\s]', re.UNICODE)
_HAN = re.compile(f'[{_CJK}]')
_LEXICON = frozenset(WORDS).union(_ALIASES,meaning.CUES)
_LENGTHS = {}
for _word in _LEXICON:
    if len(_word) > 2:
        _LENGTHS.setdefault(_word[:2], set()).add(len(_word))


def _terms(s, singles=True):
    """Keep unknown names searchable even when dictionary boundaries shift."""
    for m in _RUN.finditer(s):
        word = m.group()
        if not _HAN.match(word):
            if word.isalnum() or unicodedata.category(word[0]) == 'So':
                yield word
            continue
        if singles or len(word) == 1:
            yield from word
        for i in range(len(word) - 1):
            pair = word[i:i+2]
            yield pair
            for size in _LENGTHS.get(pair, ()):
                if i + size <= len(word) and word[i:i+size] in _LEXICON:
                    yield word[i:i+size]


def _term_key(term):
    # Keep negative candidate keys disjoint from exact 24-bit pixel values.
    return -1 - (int.from_bytes(_digest(term)[:8], 'big') >> 1)


def _scoped(code, switch):
    if lingua314.WORD <= code < lingua314.TAG:
        return switch << 24 | code
    return code


def _pixel_keys(text, lang):
    switch = None
    for rgb in lingua314.codes(text, lang=lang):
        if rgb >= lingua314.SWITCH:
            switch = rgb
        yield _scoped(rgb, switch)


_NUMBERED = re.compile(
    r'(项目|任务|重要|优先级|版本号?|类别|编号|項目|專案|任務|優先級|版本號|編號|project|task|version|priority)'
    r'\s*(?:第|编号|号|[#:=-]|no\.?|id)?\s*([0-9]{1,32})(?![0-9])')


def _identifiers(text, tags=()):
    # The original digits are identity-bearing. 项目1 and 项目01 are distinct.
    return {name + '\0' + digits for s in (text, *tags)
            for name, digits in _NUMBERED.findall(_norm(s))}


def _postings(text, lang, tags):
    out = {_term_key(t): 1 for t in set(_terms(_norm(text)))}
    for ident in _identifiers(text, tags):
        out[_term_key(ident)] = 1
    for rgb in _pixel_keys(text, lang):
        out[rgb] = 1
    for tag in tags:
        for rgb in lingua314.tag_codes(tag):
            out[rgb] = 2
        for term in _terms(_norm(tag)):
            out[_term_key(term)] = 2
    return out


_UPDATE = re.compile(r'最终|最新|确认|已定|敲定|定稿|决定|采用|批准|改为|改成|更正|改到|变更|换成|调整为|更新为|修正|定为|定在|取消|撤销|作废|\b(?:approved|confirmed|final|decided|revised|changed|cancelled|corrected)\b', re.I)
_TENTATIVE = re.compile(r'[?？]|建议|提议|考虑|打算|也许|可能|备选|计划|暂定|如果|假设|未定|待定|尚未|未确认|未批准|否决|不改|不要|不能|并非|原先|最初|原来|\b(?:proposed|suggested|might|draft|rejected|originally|not|if)\b', re.I)
_FIELD = re.compile(r'预算|经费|费用|负责人|交付日期|交付时间|截止日期|截止时间|日期|时间|会议室|场地|地点|地址|主题色|主色调|主色|颜色|配色|代号|名称|版本|端口|数据库|方案|deadline|owner|venue|budget|color|colour')
_OLD = re.compile(r'^\s*(?:旧版|旧方案|已废弃|已作废|已过期|已搁置|old|obsolete|superseded)\s*[:：]', re.I)
_ARCHIVED = {'已搁置', '搁置', '已擱置', '已废弃', '已过期', '旧版'}
_PREFIX = re.compile(r'^(?:请)?(?:帮我)?(?:记住|记下|保存|记录|存档|牢记|备忘|更新|修正|更正|明确|项目说明|最新决定|最终决定|remember\b|update\b|correction\b)[: ,]*')


def _decision(text, tags):
    """Only supersede short single-field notes with an explicit confirmed change."""
    if len(text) > 160 or _TENTATIVE.search(text):
        return None, False
    s = _norm(text).strip(' \t\r\n。.！!')
    if re.search(r'[\n。;!]', s):
        return None, False
    fields = list(_FIELD.finditer(s))
    if len(fields) != 1:
        return None, False
    field = fields[0]
    subject = _UPDATE.sub('', _PREFIX.sub('', s[:field.start()])).strip(' :,-的')
    if len(subject) > 45 or ',' in subject:
        return None, False
    ids = sorted(_identifiers(text, tags))
    key = _digest(subject + '/' + field[0] + '/' + '/'.join(ids))
    return key, bool(_UPDATE.search(s) or re.match(r'(?:更新|update|correction)\s*:', s))


def _meta(row,labels):
    obj={name:row[name] for name in ('id','created','role','lang','level','state','bytes')}
    return dict(obj,tags=labels)

def _unpack(row):
    return _meta(row,binpx.tags(row['bin'])),binpx.decode(row['bin'])

def _add(db,writer,text,*,tags=(),lang='auto',role='user',level=5,event_id='',source=None):
    _level(level)
    if type(text) is not str or not text.strip():raise ValueError('empty record')
    tags=list(dict.fromkeys([tags] if isinstance(tags,str) else tags))
    event=source['event'] if source is not None else (_digest(str(event_id)) if event_id else None)
    if event:
        prior=db.execute(f'SELECT {_COLUMNS},bin FROM records WHERE event=?',(event,)).fetchone()
        if prior:return dict(_unpack(prior)[0],duplicate=True)
    data=binpx.encode(text,lang=lang,tags=tags)
    if binpx.decode(data)!=text or binpx.tags(data)!=tags:raise ValueError('binary round trip failed')
    subject,update=_decision(text,tags) if role=='user' else (None,False)
    state='shelved' if _OLD.match(text) or _ARCHIVED.intersection(tags) else 'active'
    uid=uuid.uuid4().hex
    created=int(time.time())
    seq=None
    if source is not None:
        seq,uid,created,state,subject,update=(source[k] for k in ('seq','id','created','state','subject','revision'))
    route=meaning.sketch(_windows(text),_terms,_norm) if len(text)>360 else b''
    cur=db.execute("""INSERT INTO records(seq,id,event,created,role,lang,level,state,subject,revision,bin,route)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(seq,uid,event,created,role,lang,level,state,subject,int(update),data,route))
    writer.add(cur.lastrowid,_postings(text,lang,tags))
    return dict(id=uid,created=created,role=role,lang=lang,level=level,state=state,
                bytes=len(data),tags=tags,duplicate=False)

def save(root,project,text,*,tags=(),lang='auto',role='user',level=5,event_id=''):
    writer=delta318.Append()
    with _open(root,project,write=True,append=writer) as db:
        result=_add(db,writer,text,tags=tags,lang=lang,role=role,level=level,event_id=event_id)
        writer.flush()
        return result

def save_batch(root,project,entries):
    """Atomic bulk ingestion. Same validation, pixel stream, decision state and postings as save."""
    writer=delta318.Append()
    with _open(root,project,write=True,append=writer) as db:
        count=0
        for entry in entries:
            if 'source' in entry:raise ValueError('source is reserved for migration')
            count+=not _add(db,writer,**entry)['duplicate']
        writer.flush()
        return count

def migrate314(root,project,*,from315=False,from317=False,from318=False):
    """One-way opt-in COPY. Refuses merging or overwriting. The old database stays intact."""
    from contextlib import closing
    origin='library318' if from318 else 'library317' if from317 else ('library315' if from315 else 'library')
    path=desktop314.inside(Path(root)/origin/(project_id(project)+'.sqlite3'))
    if not path.is_file():raise FileNotFoundError(path)
    for suffix in ('-journal','-wal','-shm'):desktop314.inside(str(path)+suffix)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as old,_open(root,project,write=True) as db:
        desktop314.sql_memory(old)
        old.row_factory=sqlite3.Row
        old.execute('PRAGMA trusted_schema=OFF')
        old.execute('BEGIN')
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM records LIMIT 1').fetchone():
            raise ValueError('3.19 项目已有记录，禁止覆盖或合并。')
        writer=packed.Writer(db)
        count=0
        for row in old.execute('SELECT * FROM records ORDER BY seq'):
            if from315 or from317 or from318:
                text,info=binpx.decode(row['bin']),dict(tags=binpx.tags(row['bin']))
            else:text,info=lingua314.unpack(row['png'])
            result=_add(db,writer,text,tags=info['tags'],lang=row['lang'],role=row['role'],level=row['level'],source=row)
            if result['duplicate'] or result['id']!=row['id']:raise ValueError('migration identity mismatch')
            count+=1
        writer.flush()
        return count

def _record(db,id):
    if db is None:raise KeyError(id)
    row=db.execute(f'SELECT {_COLUMNS},bin,seq FROM records WHERE id=?',(id,)).fetchone()
    if row is None:raise KeyError(id)
    return row

def read(root,project,id):
    with _open(root,project) as db:
        meta,text=_unpack(_record(db,id))
    return dict(meta,text=text)

def export_png(root,project,id):
    item=read(root,project,id)
    return lingua314.encode(item['text'],lang=item['lang'],tags=item['tags'])

def change(root,project,id,action):
    if action not in ('shelve','restore','delete'):raise ValueError('unknown action')
    with _open(root,project,write=True) as db:
        db.execute('BEGIN IMMEDIATE')
        row=_record(db,id)
        obj=_meta(row,binpx.tags(row['bin']))
        if action=='delete':
            packed.remove(db,row['seq'])
            db.execute('DELETE FROM records WHERE id=?',(id,))
            obj['state']='deleted'
        else:
            obj['state']='shelved' if action=='shelve' else 'active'
            db.execute('UPDATE records SET state=? WHERE id=?',(obj['state'],id))
        binpx.clear_cache()
        return obj

def listing(root,project,*,state='active',limit=100,offset=0):
    if state not in ('active','shelved','all'):raise ValueError('unknown state')
    with _open(root,project) as db:
        if db is None:return []
        rows=db.execute(f"SELECT {_COLUMNS},bin FROM records WHERE (?='all' OR state=?) ORDER BY seq DESC LIMIT ? OFFSET ?",
                        (state,state,max(0,int(limit)),max(0,int(offset))))
        return [dict(_meta(row,binpx.tags(row['bin'])),text=binpx.read(row['bin'],0,160)) for row in rows]


def stats(root, project):
    with _open(root, project) as db:
        if db is None:
            return dict(total=0, active=0, shelved=0, bytes=0, disk_bytes=0)
        total, active, size = db.execute(
            "SELECT count(*),count(*) FILTER (WHERE state='active'),coalesce(sum(length(bin)),0)"
            " FROM records").fetchone()
        disk = db.execute('PRAGMA page_count').fetchone()[0] * db.execute('PRAGMA page_size').fetchone()[0]
        return dict(total=total, active=active, shelved=total-active, bytes=size, disk_bytes=disk)


# Search depth is independent of the detail level used at capture.
# Literal, partial, synonymous, related, then individual character evidence.
_STOP = set("""the a an what wherefore who whenever is was does do did and or my our your of to at on
    about have we it please tell me now currently current latest how which that there for in
    谁 是 的 了 有 在 和 吗 呢 啊 我 你 他 它 要 把 是谁 是在 怎么 多少 这个 现在 之前
    那个 一下 什么 请问 能否 可以 具体 目前 最新 最后 我们 你们 帮我 有没有 记得 还是
    是多 是什 哪个 哪些 有没有 最终 原来 上次 怎么样 之前的""".split())
_GENERIC = set('项目 最新 最终 现在 记录 记忆 问题 确认 决定 使用 需要 关于 这个 目前 内容 project current latest'.split())
_RELATED = (
    '项目 任务 目标 计划 项目组', '负责人 负责 团队 成员 联系 联络 经理 分工',
    '版本 发布 更新 进度 上线 交付', '预算 费用 上限 限额 金额 付款',
    '日期 时间 截止 期限 交付 提交', '文档 报告 资料 说明 附件',
    '主题 风格 配色 设计 视觉', '场地 举办 举行 会议 会场 活动 集合',
    '进度 完成 待办 任务 安排', '开发 程序 软件 代码 编程',
    '存储 保存 备份 位置 路径', 'deadline delivery date release',
)
_COLOR = re.compile(
    r'(?:(?P<lang>[a-z]{2,3})\s*:\s*)?(?:(?:色号|像素|颜色|code|pixel|rgb)\s*:?\s*)?'
    r'(?:(?:#|0x)(?P<hex>[0-9a-f]{6})|(?P<dec>\d{1,8})|\(\s*(?P<r>\d{1,3})\s*,'
    r'\s*(?P<g>\d{1,3})\s*,\s*(?P<b>\d{1,3})\s*\))')


def _color(q):
    m = _COLOR.fullmatch(q)
    if m is None:
        return None, None
    if m['hex']:
        n = int(m['hex'], 16)
    elif m['dec']:
        n = int(m['dec'])
    else:
        rgb = bytes(int(m[name]) for name in ('r', 'g', 'b'))
        n = int.from_bytes(rgb, 'big')
    if n > 0xffffff:
        if q.isdecimal():
            return None, None
        raise ValueError('invalid pixel code')
    lang = m['lang']
    if lang and lang not in lingua314.languages():
        raise ValueError('unknown language')
    return n, lang


def _query(q, level):
    core = re.sub(r'请问|麻烦|帮我|想知道|告诉我|之前|现在|我们|最后|最新|具体|的|是谁|是多少|是什么', ' ', q)
    primary = set(_terms(core, singles=False)) - _STOP
    # A multi-character field should not score again for every overlapping
    # bigram. Distinctive names must outrank generic field-only matches.
    for w in tuple(primary):
        if len(w) > 2 and w in _ALIASES:
            primary.difference_update(w[i:i+2] for i in range(len(w)-1))
    if primary - _GENERIC:
        primary -= _GENERIC
    if not primary and len(q) <= 4:
        primary = set(_terms(q, singles=False))
    weights = {w: (2 if w in _ALIASES else 3) for w in primary}
    if level >= 3:
        meaning.expand(q,weights)
        for word in primary:
            for alias in _ALIASES.get(word, ()):
                weights.setdefault(alias, 1.55)
    if level >= 4:
        for group in _RELATED:
            words = group.split()
            if primary.intersection(words):
                for word in words:
                    weights.setdefault(word, .8)
    if level == 5:
        for c in _HAN.findall(q):
            if c not in _STOP:
                weights.setdefault(c, .2)
    return primary, weights


def _windows(body, width=360):
    for start in range(0, len(body), width // 2):
        yield start, body[start:start+width]
        if start + width >= len(body):
            break


def _extract(body, tags, q, primary, weights, level, identifiers):
    """Score overlapping windows of original characters, preserving exact offsets."""
    tag_terms = {term for tag in tags for term in _terms(_norm(tag))}
    numbers = {w for w in primary if w.isdecimal()}
    singles = level == 5 or any(len(t) == 1 for t in primary)
    exact_tag = any(q == _norm(tag) for tag in tags)
    top, centered, offset = 0, False, None
    for start, segment in _windows(body):
        s = _norm(segment)
        if identifiers:
            numbered = _identifiers(s, tags)
            if not identifiers.intersection(numbered):
                continue
            if any(other.split('\0')[0] == wanted.split('\0')[0]
                   for other in numbered - identifiers for wanted in identifiers):
                continue
        terms = set(_terms(s, singles=singles))
        matched = weights.keys() & (terms | tag_terms)
        if numbers and not numbers.intersection(matched):
            continue
        if not matched:
            continue
        direct = primary.intersection(matched)
        exact = q in s or exact_tag
        if level == 1 and not (exact or direct == primary):
            continue
        if level == 2 and not exact and 3 * len(direct) < len(primary):
            continue
        if not direct and not any(weights[t] > .2 for t in matched) and len(matched) < 2:
            continue
        score = sum(weights[w] * (1.3 if w in tag_terms else 1) for w in matched)
        if exact:
            score += 6
        if exact_tag:
            score += 5
        if _TENTATIVE.search(segment):
            score *= .72
        elif _UPDATE.search(segment):
            score *= 1.22
        # A tie between adjacent windows should leave room for the value
        # following a cue, even if the first window ended on the cue itself.
        inside = any(w in s[45:-90] for w in matched - tag_terms)
        if (score, inside) > (top, centered):
            top, centered, offset = score, inside, start
    return top, offset


def _color_start(blob,tags,key):
    """Scan aligned RGB codes. Respect the in-band language at each match."""
    if any(key in lingua314.tag_codes(t) for t in tags):return 0
    data=binpx.rgb(blob)
    low=key & 0xffffff
    target=scan315.find(data,low)
    if target<0:return None
    frame=binpx._Frame(blob)
    block=0
    while target>=0:
        while block+1<frame.count and frame.ends(block)[1]<=target:block+=1
        begin=frame.ends(block-1)[1] if block else 0
        offset,_,language,_=frame.block(block)
        switch=lingua314.SWITCH+language
        for j in range(begin,target):
            color=int.from_bytes(data[3*j:3*j+3],'big')
            if color>=lingua314.SWITCH:
                switch=color
            elif color<=0x10ffff:offset+=1
            elif color<lingua314.WORD:offset+=len(lingua314._COMMON[color-lingua314.UNIVERSAL])
            else:offset+=len(lingua314._bank(lingua314._LANGS[switch-lingua314.SWITCH])[1][color])
        if _scoped(low,switch)==key:return max(0,offset-100)
        target=scan315.find(data,low,target+1)
    return None

def _passage(blob,route,tags,q,primary,weights,level,identifiers):
    best=(0,None,None)
    centered=False
    starts=meaning.order(route,weights)
    for rank,start in enumerate(starts):
        # A sketch can overestimate support. Never return evidence from the sketch.
        text=binpx.read(blob,start,start+360)
        score,match=_extract(text,tags,q,primary,weights,level,identifiers)
        if match is None:continue
        norm=_norm(text)
        score+=meaning.phrase_bonus(q,norm)
        interior=any(w in norm[45:-90] for w in primary)
        if (score,interior)>(best[0],centered):
            best=(score,start,text)
            centered=interior
        if level<5 and rank>=1 and best[0]>0:break
    return best

def streaming_search(root, project, query, *, level=3, limit=6, role='user'):
    """Return only user evidence by default. Use role=None for all speakers.

    Accept #RRGGBB, rgb(r,g,b), 0xRRGGBB or 色号 followed by a decimal.
    Scoped word and sentence codes default to zh, e.g. en:#400001 for English.
    """
    _level(level)
    limit = int(limit)
    q = _norm(query).strip()
    if not q or limit <= 0:
        return []
    code, scope = _color(q)
    if code is None or q.isdecimal():
        primary, weights = _query(q, level)
    else:
        primary, weights = set(), {}
    keys = {_term_key(w): weight for w, weight in weights.items()}
    identifiers = _identifiers(q) if code is None else set()
    for ident in identifiers:
        keys[_term_key(ident)] = sum(weights.values()) + 1
    if code is not None:
        switch = int(lingua314.languages()[scope or 'zh'][1:], 16)
        code = _scoped(code, switch)
        keys[code] = 8
    elif primary:
        # Language-local colors are hints only. Recheck every verbal hit on
        # the original text so an equal code in another language cannot match.
        for rgb in _pixel_keys(query, 'auto'):
            if lingua314.UNIVERSAL <= (rgb & 0xffffff) < lingua314.TAG:
                keys[rgb] = .25
    if not keys:return []
    cap=max(limit,(12,24,48,96)[level-1]) if level<5 else -1
    hits=[]
    with _open(root,project) as db:
        if db is None:return []
        db.execute('BEGIN')
        first_quality=None
        # Decode only the leading candidates. Expand on failed validation,
        # weak evidence or ties. Level five explicitly checks all candidates.
        for rank,(doc,quality) in enumerate(packed.candidates(db,keys,cap,role)):
            if first_quality is None:first_quality=quality
            if level<5 and len(hits)>=limit:
                if code is not None and not weights:break
                if rank>=max(limit,(6,8,10,18)[level-1]) and quality<first_quality:break
            row=db.execute(f'SELECT {_COLUMNS},bin,route FROM records WHERE seq=?',(doc,)).fetchone()
            blob=row['bin']
            tags=binpx.tags(blob)
            start=None
            if code is not None:
                start=_color_start(blob,tags,code)
            if start is not None:
                score=8.
                text=binpx.read(blob,start,start+360)
            elif weights:
                score,start,text=_passage(blob,row['route'],tags,q,primary,weights,level,identifiers)
            if start is None:continue
            meta=_meta(row,tags)
            if meta['role']!='user':score*=.65
            if {'最新','决定','重要'}.intersection(tags):score*=1.1
            if weights:score*=.65+.35*quality/max(first_quality,1)
            obj=dict(meta,text=text,start=start,end=start+len(text),score=round(score,4))
            heapq.heappush(hits,(obj['score'],doc,obj))
            if len(hits)>limit:heapq.heappop(hits)
    hits.sort(reverse=True)
    return [obj for _,_,obj in hits]


def migrate315(root,project):
    return migrate314(root,project,from315=True)

def migrate318(root,project):
    return migrate314(root,project,from318=True)

def migrate317(root,project):
    return migrate314(root,project,from317=True)

def prepare(root,project):
    from search316 import prepare
    return prepare(root,project)

def diagnostics():
    from search316 import diagnostics
    return diagnostics()

def search(root,project,query,*,level=3,limit=6,role='user'):
    from search316 import search
    return search(root,project,query,level=level,limit=limit,role=role)
