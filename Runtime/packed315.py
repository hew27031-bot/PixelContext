"""Sparse/dense posting pages for fixed color IDs and normalized text terms.
One term owns a series of 256-document pages. Whole hits are ranked as bit sets.
"""
import math
from heapq import heappop, heappush
from itertools import islice

WIDTH=256
def pack(bits):
    if bits.bit_count()>=32:
        return bits.to_bytes(32,'little')
    out=bytearray()
    while bits:
        low=bits & -bits
        out.append(low.bit_length()-1)
        bits ^= low
    return bytes(out)

def unpack(raw):
    if len(raw)==32:return int.from_bytes(raw,'little')
    if len(raw)>32:raise ValueError('malformed index page')
    return sum(1<<bit for bit in raw)

def chunks(items):
    it=iter(items)
    while row:=list(islice(it,450)):yield row

def load(db,terms,page=None):
    for block in chunks(terms):
        marks=','.join('?'*len(block))
        sql=f'SELECT term,page,hits,tags FROM postings WHERE term IN ({marks})'
        if page is not None:
            sql+=' AND page=?'
            block.append(page)
        for term,band,hits,tags in db.execute(sql,block):
            yield term,band,unpack(hits),unpack(tags)

def update(db,page,delta,delete=False):
    for term,_,prev,prev_tags in load(db,delta,page):
        hits,tags=delta[term]
        if delete:delta[term]=(prev & ~hits,prev_tags & ~hits)
        else:delta[term]=(hits|prev,tags|prev_tags)
    db.executemany('INSERT OR REPLACE INTO postings VALUES (?,?,?,?)',
        ((key,page,pack(bits),pack(tags)) for key,(bits,tags) in delta.items() if bits))
    if delete:
        db.executemany('DELETE FROM postings WHERE term=? AND page=?',
                       ((key,page) for key,(bits,_) in delta.items() if not bits))

def put(delta,seq,terms):
    mask=1<<((seq-1)%WIDTH)
    for key,w in terms.items():
        bits,tags=delta.get(key,(0,0))
        delta[key]=(bits|mask,tags|mask if w==2 else tags)

class Writer:
    def __init__(self,db):
        self.db=db
        self.page=None
        self.delta={}
    def add(self,seq,terms):
        p=(seq-1)//WIDTH
        if self.page!=p:
            self.flush()
            self.page=p
        put(self.delta,seq,terms)
    def flush(self):
        if self.delta:
            update(self.db,self.page,self.delta)
            self.delta.clear()

def remove(db,seq):
    # Delete by actual indexed membership even after language or lookup rules change.
    page=(seq-1)//WIDTH
    mask=1<<((seq-1)%WIDTH)
    rows=db.execute('SELECT term,hits FROM postings WHERE page=?',(page,))
    delta={t:(mask,0) for t,raw in rows if unpack(raw)&mask}
    update(db,page,delta,True)

def ranked(db,keys):
    """Frequency-weighted bitset scoring. No body is read in this step."""
    by_page={}
    freq={}
    for term,page,bits,tags in load(db,keys):
        by_page.setdefault(page,[]).append((term,bits,tags))
        freq[term]=freq.get(term,0)+bits.bit_count()
    n=db.execute('SELECT coalesce(max(seq),0) FROM records').fetchone()[0]
    # Downweight common words without excluding them, even at full recall.
    weights={term: max(1,round(8*keys[term]*(1+math.log((n+1)/(count+1)))))
             for term,count in freq.items()}
    queue=[]
    for page,items in by_page.items():
        # Keep disjoint sets of docs with equal integer score, so frequent
        # words need no per-document objects. Scores use integer quantization.
        groups={}
        used=0
        for term,bits,tags in items:
            for active,inc in ((bits,weights[term]),(tags,weights[term])):
                if not active:continue
                delta={}
                for score,group in tuple(groups.items()):
                    common=active & group
                    if common:
                        delta[score+inc]=common
                        remain=group^common
                        if remain:groups[score]=remain
                        else:del groups[score]
                for score,group in delta.items():groups[score]=groups.get(score,0)|group
                fresh=active & ~used
                if fresh:groups[inc]=groups.get(inc,0)|fresh
                used|=active
        for quality,group in groups.items():
            heappush(queue,(-quality,-page,group))
    while queue:
        quality,neg_page,mask=heappop(queue)
        while mask:
            j=mask.bit_length()
            yield -neg_page*WIDTH+j,-quality
            mask^=1<<(j-1)

def candidates(db,keys,cap,role):
    ranked_ids=ranked(db,keys)
    count=0
    while True:
        block=list(islice(ranked_ids,64))
        if not block:return
        where=','.join('?'*len(block))
        ids={r[0] for r in db.execute(f"""
            SELECT r.seq FROM records r WHERE r.seq IN ({where})
            AND r.state='active' AND (? IS NULL OR r.role=?)
            AND NOT EXISTS (SELECT 1 FROM records n WHERE n.subject=r.subject
                AND n.seq>r.seq AND n.revision=1 AND n.state='active')""",
              [x[0] for x in block]+[role,role])}
        for doc,quality in block:
            if doc not in ids:continue
            yield doc,quality
            count+=1
            if cap>0 and count>=cap:return

