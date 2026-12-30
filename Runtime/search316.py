"""Process-local read-through acceleration for PXB1 archives.

No disk sidecar. Membership and answers are scoped to the project's verified
database file. Checked local appends extend the view. External changes discard it.
"""
from collections import Counter,OrderedDict
from functools import lru_cache
import hashlib,math,os,re,stat,sys,threading,time,unicodedata
from array import array
from pathlib import Path
import library314 as lib
import event318 as event, affinity318 as aff, delta318, guard318
import binary315 as binary, lingua314 as px, fast316 as fast, graph316 as graph

# A bounded accelerator, not an additional persistent corpus.
MAX_FILE=144<<20
MAX_BODY=12<<20
MAX_DOC=32000
MAX_REFS=7_000_000
MAX_TERMS=240000
MAX_QUERIES=256
_STATE=None
_LOCK=threading.RLock()
_COUNTER=Counter()
_SPLIT=re.compile(r'[^。！？\r\n；!?]{8,}')
_UNITS=re.compile(r'[\u3400-\u9fff]{2,}')
_QUOTE=re.compile(r'[《「【“『]([^》」】”』]{2,64})[》」】”』]')
_SKIP=frozenset('我你他她它们的在了之有与而要是吗呢阿啊这那个么什么谁哪多少一二三些到地想还请把给做可以不都该将和由需要怎样如何让从能得后前里边于时下用被几按上下为也会再就对来有新先当去很着只更个并或着')
class Capacity(Exception):pass

def reset():
    global _STATE
    with _LOCK:
        _STATE=None
        _COUNTER.clear()
        binary.clear_cache()

def diagnostics():
    with _LOCK:
        result=dict(_COUNTER)
        result.update(backend=fast.backend(),resident=bool(_STATE and _STATE[2]))
        if result['resident']:
            snap=_STATE[2]
            result.update(docs=len(snap.docs),keys=len(snap.post),cached_queries=len(snap.cache),
                          posting_bytes=snap.refs*4,body_bytes=snap.size)
        return result

def _stamp(path,proj):
    # Never follow a newly substituted link through a cached project key.
    f=os.stat(path,follow_symlinks=False)
    if not stat.S_ISREG(f.st_mode) or f.st_nlink!=1 or f.st_file_attributes & 1024:
        raise ValueError('Unsafe pixel database')
    p=os.stat(proj)
    for extra in ('-wal','-journal','-shm'):
        if os.path.lexists(path+extra):return None
    return (f.st_dev,f.st_ino,f.st_mtime_ns,f.st_ctime_ns,f.st_size,p.st_dev,p.st_ino)

_OFFSETS=tuple(tuple(i for i in range(8) if x & 1<<i) for x in range(256))
def _column(rows):
    values=array('I')
    for band,hits,tags in rows:
        base=band*256+1
        tag=lib.packed.unpack(tags)
        if len(hits)==32:
            base8=base
            for x in hits:
                if x:
                    for offset in _OFFSETS[x]:
                        values.append(base8+offset)
                base8+=8
            if tag:
                count=sum(x.bit_count() for x in hits)
                for k in range(len(values)-count,len(values)):
                    if tag & (1<<(values[k]-base)):values[k]|=0x80000000
        elif tag:
            values.extend((base+b)|(0x80000000 if tag&(1<<b) else 0) for b in hits)
        else:values.extend(base+b for b in hits)
    if sys.byteorder!='little':values.byteswap()
    return values.tobytes()

def _entity(text):
    # Phrase anchors in a title, a quoted name, or the first clause.
    quoted=_QUOTE.search(text[:96])
    if quoted:return quoted[1]
    return re.split(r'[\s，。？！,;:：|｜、；（(]',text[:32],1)[0]

class Record:
    __slots__=('meta','raw','text','norm','title','features','tagwords','hints','modifier','head','actions','focus_buffer')
    def __init__(self,r):
        frame=binary._Frame(r['bin'])
        self.text=binary._read_frame(frame)
        self.raw=bytes(frame.body)
        self.meta=lib._meta(r,frame.labels)
        norm=lib._norm(self.text)
        self.norm=self.text if norm==self.text else norm
        self.title=_entity(self.norm)
        self.head=re.split(r'[\r\n。！？]',self.norm[:96],1)[0]
        if len(self.head)<48:self.head=self.norm[:108]
        self.actions=aff.features(self.norm)
        self.features=graph.features(self.norm)
        self.tagwords=frozenset(w for t in frame.labels for w in lib._terms(lib._norm(t)))
        self.hints=[]
        self.focus_buffer=None
        self.modifier=1.0
        if len(norm)<=200:
            if lib._TENTATIVE.search(norm):self.modifier=.85
            elif lib._UPDATE.search(norm):self.modifier=1.08

def _routes(documents):
    # Repeated instructions and background paragraphs should not displace
    # distinctive evidence in a long note. Hashes here are routing hints only.
    counts=Counter()
    for doc in documents.values():
        if len(doc.text)<=360:continue
        spans=[(x.start(),x.end(),hash(x[0].strip())) for x in _SPLIT.finditer(doc.text)]
        counts.update({k for a,b,k in spans})
        doc.hints=spans
    for doc in documents.values():
        if doc.hints:
            doc.hints=[(a,b,1/(1+.5*math.log(counts[h]))) for a,b,h in doc.hints]

class Snapshot:
    def __init__(self,db):
        self.cache=OrderedDict()
        self.termkey=lru_cache(maxsize=49152)(lib._term_key)
        self.n,self.size=db.execute("SELECT coalesce(max(seq),0),coalesce(sum(length(bin)),0) FROM records").fetchone()
        if self.n>MAX_DOC or self.size>MAX_BODY:raise Capacity
        masks={None:bytearray(self.n+1),'user':bytearray(self.n+1),'assistant':bytearray(self.n+1)}
        self.docs={}
        sql=f"""SELECT seq,{lib._COLUMNS},bin FROM records r WHERE r.state='active'
          AND NOT EXISTS(SELECT 1 FROM records n WHERE n.subject=r.subject AND n.seq>r.seq
            AND n.revision=1 AND n.state='active')"""
        for row in db.execute(sql):
            i=row['seq']
            if not 1<=i<=self.n:raise ValueError('bad document id')
            item=Record(row)
            self.docs[i]=item
            masks[None][i]=1
            if row['role'] in masks:masks[row['role']][i]=1
        _routes(self.docs)
        self.anchor=_anchormap(self.docs)
        self.events=event.Index(self.docs)
        # Repeated contextual words already known while preparing the index.
        for key in self.events.header:
            self.termkey(key)
            self.termkey(key[0])
            self.termkey(key[1])
        self.allow={r:bytes(v) for r,v in masks.items()}
        self.post={}
        self.refs=0
        def finish(t,batch):
            buf=_column(batch)
            self.refs+=len(buf)//4
            if self.refs>MAX_REFS or len(self.post)>MAX_TERMS:raise Capacity
            self.post[t]=buf
        last=None
        batch=[]
        for t,page,bits,tags in db.execute('SELECT term,page,hits,tags FROM postings ORDER BY term,page'):
            if last!=t:
                if batch:finish(last,batch)
                last=t;batch=[]
            batch.append((page,bits,tags))
        if batch:finish(last,batch)
        binary.clear_cache()

def _snapshot(root,project,force=False):
    global _STATE
    key=(os.path.abspath(root),os.path.abspath(project))
    if _STATE and not force and _STATE[0]==key:
        _,path,snap,stamp=_STATE
        try:
            current=_stamp(path,key[1])
            if stamp is not None and stamp==current and (snap is None or snap.watch.version()==snap.generation):return snap
        except FileNotFoundError:pass
    _STATE=None
    path=str(Path(root)/'library319'/(lib.project_id(project)+'.sqlite3'))
    now=time.perf_counter_ns()
    with lib._open(root,project) as db:
        if db is None:return None
        db.execute('BEGIN')
        stamp=_stamp(path,key[1])
        if stamp is None:return None
        try:
            if stamp[4]>MAX_FILE:raise Capacity
            snap=Snapshot(db)
            snap.watch=guard318.Watch(path)
            snap.generation=snap.watch.version()
        except Capacity:
            snap=None
        if _stamp(path,key[1])!=stamp:return None
    _STATE=key,path,snap,stamp
    _COUNTER['loads']+=1
    _COUNTER['load_ns']+=time.perf_counter_ns()-now
    return snap

def prepare(root,project):
    with _LOCK:
        _snapshot(root,project,True)
        return diagnostics()

def _copy(rows):
    return [dict(row,tags=list(row['tags'])) for row in rows]

def search(root,project,query,*,level=3,limit=6,role='user'):
    lib._level(level)
    limit=int(limit)
    if not query.strip() or limit<=0:return []
    # Complex literal, language-scoped or exhaustive requests retain the
    # verified streaming path. Small and ordinary natural requests use C++.
    q=lib._norm(query).strip()
    if (level in (1,5) or role not in ('user','assistant',None) or len(q)>1200
        or lib._color(q)[0] is not None or lib._identifiers(q)):
        return lib.streaming_search(root,project,query,level=level,limit=limit,role=role)
    with _LOCK:
        snap=_snapshot(root,project)
        if snap is None:
            _COUNTER['streaming']+=1
            return lib.streaming_search(root,project,query,level=level,limit=limit,role=role)
        key=(q,role,level,limit)
        result=snap.cache.get(key)
        if result is not None:
            snap.cache.move_to_end(key)
            _COUNTER['query_hits']+=1
            return _copy(result)
        _COUNTER['query_misses']+=1
        result=_retrieve(snap,query,q,level,limit,role)
        if limit<=12:
            snap.cache[key]=result
            if len(snap.cache)>MAX_QUERIES:snap.cache.popitem(last=False)
        return _copy(result)

def _anchors(text):
    # Character ngrams index titles and embedded proper names, not record numbers.
    found=set()
    for s in (text[:112],*_QUOTE.findall(text)):
        for token in _UNITS.findall(s):
            found.update(token[i:i+3] for i in range(len(token)-2))
    return found

def _anchormap(docs):
    groups={}
    for doc,item in docs.items():
        for name in _anchors(item.norm):
            if name not in groups:
                if len(groups)>=190000:continue
                groups[name]=array('I')
            groups[name].append(doc)
    return {k:a.tobytes() for k,a in groups.items()}

@lru_cache(maxsize=8192)
def _weight(n,df):
    return 1+math.log((n+1)/(df+.5))

_LATIN=frozenset('0123456789abcdefghijklmnopqrstuvwxyz')
def _match(w,text):
    if not w.isalnum() or not w.isascii():return w in text
    start=text.find(w)
    n=len(text);m=len(w)
    while start>=0:
        if (not start or text[start-1] not in _LATIN) and (start+m==n or text[start+m] not in _LATIN):return True
        start=text.find(w,start+1)
    return False

def _terms(snap,q,level,primary,lex,anchors=True):
    useful={}
    cols=[]
    for w in sorted(lex):
        data=snap.post.get(snap.termkey(w))
        if not data:continue
        value=_weight(snap.n,len(data)//4)
        boost=1 if w in primary else min(.55,lex[w]/4.2)
        wt=boost*value*(1.15 if len(w)>2 else 1.)
        cols.append((data,wt))
        useful[w]=wt
    gram=set()
    for word in (_UNITS.findall(q) if anchors else ()):
        for i in range(len(word)-2):
            gram.add(word[i:i+3])
    anchored=set()
    for g in sorted(gram):
        if g in lib._ALIASES or any(c in '的是了谁吗' for c in g):continue
        data=snap.anchor.get(g)
        if data:
            df=len(data)//4
            if df<=max(2,snap.n//16):
                anchored.update((g[0],g[1],g[2],g[:2],g[1:],g))
                weight=4.5 if g[-1] in '省市县区镇村乡路街站' else 1.45
                cols.append((data,weight*_weight(snap.n,df)))
            elif df<=snap.n//3:cols.append((data,.54*_weight(snap.n,df)))
    # A single Chinese character can carry the part of an indirect question
    # absent from the dictionary. Never let it establish evidence by itself.
    weak={}
    if level>=3:
        for c in sorted(set(lib._HAN.findall(q))-_SKIP):
            if c in useful:continue
            data=snap.post.get(snap.termkey(c))
            if not data:continue
            weight=.31*_weight(snap.n,len(data)//4)
            weak[c]=weight
            cols.append((data,weight))
    return cols,useful,weak,anchored

def _focus_pack(useful,weak,q,shared,cue,concept_words,signals):
    # Remove time/place terms. Factual phrases and answer type cues select
    # an intact sentence. All returned documents share the same native query.
    title=set()
    for _,_,name,isctx in signals:
        if isctx:continue
        title.update(event.pairs(name))
        title.update(name)
    ask=event.focus_clause(q)
    terms={}
    for w,v in useful.items():
        if not w or w in shared or w.isdecimal():continue
        if w in ask:terms[w]=v*(1.55 if w not in title else .55)
        elif w not in q:terms[w]=v*.54
        else:terms[w]=v*.11
    for w,v in weak.items():
        if w not in shared and w in ask:terms[w]=v*(.49 if w in title else 1.97)
    for w in cue:terms[w]=max(terms.get(w,0.),3.1 if len(w)>1 else 1.2)
    for w in concept_words:terms.setdefault(w,1.15)
    if len(q)<=14 and not signals:terms[q]=max(10.,sum(terms.values()))
    if len(terms)>38:terms=dict(sorted(terms.items(),key=lambda x:-x[1])[:38])
    return fast.PreparedFocus(terms)

def _focus(record,plan):
    if len(record.text)<=360:return 0
    pos=plan.select(record)
    if len(record.norm)!=len(record.text):
        lo,hi=0,len(record.text)
        while lo<hi:
            mid=(lo+hi)//2
            if len(lib._norm(record.text[:mid]))<pos:lo=mid+1
            else:hi=mid
        pos=lo
    return max(0,min(pos,len(record.text)-360))


_ZH_PLAIN=re.compile(r'[\u3400-\u9fff0-9，。？、：！；“”《》 （）,.?!:;/\n\t-]+')
def _keyword_colors(text):
    # Equivalent to fixed auto-language tokenisation when there can be
    # no language switch, Latin or universal word. Skip literal code points.
    if _ZH_PLAIN.fullmatch(text) and px._HAN.search(text):
        trie=px._bank('zh')[2]
        prefix=px._SWITCHES['zh']<<24
        n=len(text)
        i=0
        while i<n:
            node=trie.get(text[i])
            j=end=i+1
            rgb=0
            while node is not None:
                if None in node:rgb,end=node[None],j
                if j==n:break
                node=node.get(text[j]);j+=1
            if px.WORD<=rgb<px.TAG:yield prefix|rgb
            elif px.UNIVERSAL<=rgb<px.WORD:yield rgb
            i=end
    else:
        for code in lib._pixel_keys(text,'auto'):
            if px.UNIVERSAL<=(code&0xffffff)<px.TAG:yield code

def _retrieve(snap,query,q,level,limit,role):
    primary,lex=lib._query(q,level)
    if not lex:return []
    scoped=level>=3 and len(q)>=5 and bool(_UNITS.search(q))
    eventcols=[];scope=0;ignored=set();signals=[]
    if scoped:
        eventcols,scope,ignored,signals=snap.events.context(q)
    # A strong time or place should not suppress recognition of a different activity.
    tight=bool(scope and scope.bit_count()<=max(96,snap.n//10))
    # When there is a strong initial scope, the first pass is deliberately cheap.
    # Broader concepts are delayed until the first pass cannot separate the candidates.
    no_scope=not tight
    concepts=graph.features(q) if level>=3 else frozenset()
    acts=aff.features(q) if scoped and (tight or any(p[3] for p in signals) or snap.n>=24) else frozenset()
    concept_words=aff.expand(acts) if acts else ()
    if no_scope and level>=3:
        for word,value in graph.expand(q,level).items():
            if len(word)>1:lex[word]=max(lex.get(word,0.),value*2.7)
    cols,useful,weak,anchored=_terms(snap,q,level,primary,lex,not tight)
    if not useful and not eventcols:return []
    cols+=eventcols
    if tight:cols.append((snap.events.packed_ids(scope),37.))
    colors=[]
    if primary:
        for code in dict.fromkeys(_keyword_colors(query)):
            small=code&0xFFFFFF
            if lib.lingua314.UNIVERSAL<=small<lib.lingua314.TAG:
                data=snap.post.get(code)
                if data:
                    cols.append((data,.17*_weight(snap.n,len(data)//4)))
                    colors.append(small)
    cap=max(limit,{2:22,3:24,4:80}[level])
    # The first pass intersects independent header and temporal postings in
    # Index.context. Don't traverse the entire inverted index twice. Expand
    # just the missing signals if the active scope isn't a unique identity.
    count=scope.bit_count()
    ambiguous=count!=1 or len(signals)<2
    if tight:_COUNTER['scoped_queries']+=1
    if scoped and (tight or snap.n>=24) and (ambiguous or not tight or level==4):
        _COUNTER['expanded_queries']+=1
        extra=[]
        for action in sorted(acts):
            mask=snap.events.concepts.get(action,0)
            if mask and mask.bit_count()<=min(700,max(1,int(snap.n*.26))):
                extra.append((snap.events.packed_ids(mask),3.1*_weight(snap.n,mask.bit_count())))
        words=dict.fromkeys(concept_words,2.35)
        if tight and (ambiguous or level==4):
            for w,v in graph.expand(q,level).items():words.setdefault(w,v*1.1)
        for w,v in words.items():
            if w in useful or len(w)<2:continue
            data=snap.post.get(snap.termkey(w))
            if data:
                wt=v*_weight(snap.n,len(data)//4)*.66
                extra.append((data,wt));useful[w]=wt;lex[w]=v
        # Recover a paraphrased action even when only a single unusual character agrees.
        extra.extend((snap.post[snap.termkey(w)],v*3.8) for w,v in weak.items()
                     if w not in ignored and len(snap.post[snap.termkey(w)])<=snap.n*1.25)
        if extra:
            cols.extend(extra)
            cap+=12
            _COUNTER['expanded_columns']+=len(extra)
    ranked=fast.rank(snap.n,cols,cap,snap.allow[role])
    if not ranked:return []
    _COUNTER['native_ranks']+=1
    candidates=[]
    minimum=max(limit,{2:6,3:6,4:14}[level])
    required={w for w in primary if w.isdecimal()}
    phrases={s[i:i+4] for s in _UNITS.findall(q) for i in range(len(s)-3) if s[i:i+2] in useful and s[i+2:i+4] in useful}
    for doc,raw in ranked:
        if len(candidates)>=minimum and (raw<ranked[0][1]*.90 or len(candidates)>=minimum+1):break
        r=snap.docs[doc]
        matched={w:v for w,v in useful.items() if w in r.tagwords or (_match(w,r.norm) if w.isascii() else w in r.norm)}
        if not matched or (required and required.isdisjoint(matched)):continue
        direct=primary.intersection(matched)
        if level==2 and q not in r.norm and 3*len(direct)<len(primary):continue
        if not direct and not any(lex[w]>.2 for w in matched):continue
        score=raw+.38*sum(matched.values())+2*len(direct)
        score+=sum(5.0 for phrase in phrases if phrase in r.norm)
        if q in r.norm:score+=12
        if len(q)<=40 and q in r.tagwords and any(q==lib._norm(t) for t in r.meta['tags']):score+=10
        if concepts:score+=6.0*graph.match(concepts,r.features)
        if acts:score+=14.*aff.match(acts,r.actions)
        if len(colors)>1 and len(candidates)<min(3,limit):
            hits=fast.match_many(r.raw,colors)
            score+=.16*sum(i>=0 for i in hits)
            _COUNTER['color_scans']+=1
        if r.meta['role']!='user':score*=.65
        score*=r.modifier
        candidates.append((score,doc,r))
    if not candidates:return []
    candidates.sort(reverse=True,key=lambda t:(t[0],t[1]))
    shared=ignored if scoped else anchored
    cue=event.cues(q) if level>=3 else ()
    output=[]
    plan=_focus_pack(useful,weak,q,shared,cue,concept_words,signals)
    for score,doc,r in candidates[:limit]:
        start=_focus(r,plan)
        text=r.text[start:start+360]
        output.append(dict(r.meta,text=text,start=start,end=start+len(text),score=round(score,4)))
    _COUNTER['ranked_rows']+=len(candidates)
    return output
