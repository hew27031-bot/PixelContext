"""Derived Chinese temporal and event indices. No user-defined pixel meanings."""
from array import array
from collections import Counter
import math,re
import affinity318 as aff

# Time identities are extracted independently of overlapping character grams.
_NUM='零〇一二三四五六七八九十两'
_DATE=re.compile(r'(?<![0-9零〇一二三四五六七八九十两])([0-9零〇一二三四五六七八九十两]{1,4})(年|月份?|日|号|点|时|季度|周)|(?:礼拜|周|星期)([一二三四五六日天1-7])|(?:春季|夏季|秋季|冬季|元旦|除夕|春节|[上中下]午|早晨|早上|晚上|傍晚|凌晨|清晨|午夜|黄昏|夜间|正午|深夜)')
_TRANSLATE=str.maketrans('零〇一二三四五六七八九两','001234567892')
_FIELD=frozenset('负责人 负责 由谁 牵头人 联系人 项目 之前 关于 确定 记录 决定 费用 预算 时间 地点 位置 到底 安排 参加 怎么 什么时候 哪里 哪儿 有没有 什么 哪个 多少 谁来 最近 名字 老师 他们 负责的 这次 东西 具体 提醒 那个 当天 最后 内容 活动 有人 大家 工作 可以 需要 材料 这里 这件 事项 开始 结束'.split())
_ZONE={'月份':'月','时':'点','号':'日','早上':'上午','早晨':'上午','清晨':'上午','夜间':'晚上','正午':'中午'}
_HAN=re.compile(r'[\u3400-\u9fff]{2,}')
_SKIP=set('为的了我来帮们在与和过那这请一有是吗时候把谁问想要给了他之前后哪件么嘛呢还去么上当才得会被到都用从该次当很什么')
_SUFFIX=('街道','场馆','剧场','分馆','展馆','社区','小区','中心','广场','公园','路口','学校','书院','工厂','园区','会馆','研究院','书店','营地','书屋','基地','大学','小学','中学','礼堂','医院','车站','街区','小学','工作室','广场','场地','村','省','市','镇','区','站','县','乡','路','街','馆','岛','坊','港','桥','厅','室','楼','巷','院','园','山','湖','湾')
def _number(w):
    w=w.translate(_TRANSLATE)
    if w.count('十')==1:
        a,b=w.split('十')
        return str(int(a or '1')*10+int(b or '0'))
    return str(int(w)) if w.isdigit() else w

def times(s):
    out=set()
    for m in _DATE.finditer(s):
        a,b,c=m.groups()
        if c:out.add('周'+('7' if c in '日天' else _number(c)))
        elif a:out.add(_number(a)+_ZONE.get(b,b))
        else:out.add(_ZONE.get(m[0],m[0]))
    return out

def pairs(s):
    return {w[i:i+2] for w in _HAN.findall(s) for i in range(len(w)-1)}

_OFF=tuple(tuple(i for i in range(8) if b & (1<<i)) for b in range(256))
def _binary(mask):
    ids=array('I')
    if mask.bit_count()>48:
        for i,byte in enumerate(mask.to_bytes((mask.bit_length()+7)//8,'little')):
            if byte:
                k=i<<3
                for j in _OFF[byte]:ids.append(k+j)
        return ids.tobytes()
    while mask:
        bit=mask & -mask
        ids.append(bit.bit_length()-1)
        mask^=bit
    return ids.tobytes()

class Index:
    """A limited title lexicon and posting masks for dates, terms and actions."""
    def __init__(self,docs):
        self.header={}
        self.dates={}
        self.concepts={}
        self.packed={}
        self.total=0
        for i,r in docs.items():self.add(i,r)
        budget=3*1024*1024
        for table in (self.dates,self.concepts,self.header):
            for mask in table.values():
                if mask.bit_count()<28 or mask.bit_count()>1600 or mask in self.packed:continue
                data=_binary(mask)
                self.packed[mask]=data
                budget-=len(data)
                if budget<=0 or len(self.packed)>=2048:break
            if budget<=0 or len(self.packed)>=2048:break
    def packed_ids(self,mask):
        data=self.packed.get(mask)
        if data is None:
            data=_binary(mask)
            if len(self.packed)>=3072:self.packed.clear()
            self.packed[mask]=data
        return data

    def add(self,i,r):
        bit=1<<i
        self.total+=1
        h=self.header
        # High sequence numbers would give each singleton a large bitmap.
        # Limit the index independently of the stored document data.
        budget=max(4000,min(65000,80_000_000//(i+64)))
        for key in sorted(pairs(r.head)):
            if key in h or len(h)<budget:h[key]=h.get(key,0)|bit
        for date in times(r.norm[:155]):
            if date in self.dates or len(self.dates)<2048:self.dates[date]=self.dates.get(date,0)|bit
        for f in r.actions:self.concepts[f]=self.concepts.get(f,0)|bit

    def context(self,q):
        """Recognise independent intact phrases and dates, then form a joint scope."""
        signals=[]
        ignore=set()
        dates=times(q)
        for d in sorted(dates):
            mask=self.dates.get(d,0)
            if mask and mask.bit_count()<=self.total*.75:
                signals.append((mask,86.,d,True))
        for m in _DATE.finditer(q):
            term=m[0]
            ignore.update(term)
            ignore.update(re.findall(r'[0-9]+',term))
            ignore.update(pairs(term));ignore.add(term)
        h=self.header
        clean=_DATE.sub(' ',q[:200])
        clean=re.sub(r'请问|想问问|我想知道|我想|请帮我|那次|这次|当时|那天|[的在于了里从和与是]|那家|这家|我记得|说到|说起|那回|关于|帮忙|那一?场|那一?次',' ',clean)
        for s in _HAN.findall(clean):
            i=0
            while i<len(s)-1:
                term=s[i:i+2];mask=h.get(term,0)
                if not mask or term in ignore:
                    i+=1;continue
                j=i+2
                while j<len(s) and j-i<16:
                    extra=h.get(s[j-1:j+1],0)
                    if not extra:break
                    both=extra&mask
                    if not both:break
                    if both.bit_count()*7<min(mask.bit_count(),extra.bit_count()) and j-i>=3:break
                    mask=both;j+=1
                term=s[i:j]
                n=mask.bit_count()
                if term not in _FIELD and n<=self.total*.52 and (len(term)>2 or not any(t in _SKIP for t in term)):
                    addr=len(term)>=3 and term.endswith(_SUFFIX)
                    importance=(13+min(len(term)-2,4)*8) if not addr else 112.
                    if len(term)==2 and n<3:importance=1.
                    signals.append((mask,importance,term,addr))
                i=max(i+1,j-1)
        # Retain spatial and temporal anchors while treating action names as independent terms.
        signals.sort(key=lambda p:-p[1])
        scope=0
        used=set()
        cols=[]
        for mask,w,name,isdateplace in signals[:12]:
            if mask in used:continue
            used.add(mask)
            if isdateplace:
                ignore.update(pairs(name));ignore.update(name);ignore.add(name)
            if mask.bit_count()<=1600:
                cols.append((self.packed_ids(mask),w))
            if w>=20 or (len(name)==2 and mask.bit_count()>=5 and not scope):
                if not scope:scope=mask
                elif scope&mask:scope &= mask
        return cols,scope,ignore,signals

def informative(s):
    return set(s)-_SKIP

# Answer-type cues support the last step only, never invent text.
_CUE=(
(re.compile('哪里|在哪|何处|什么地方|哪儿|去.+找|哪一?个位置|地点|具体位置|放到哪|该去哪|往哪|地[址点]'),('地点','设在','放在','安排在','移至','位置','门口','集合','位于','存放','前往','入口','放到','保管在','搬到','交到','放进','存入','送往','摆在','就在')),
(re.compile('哪天|几点|哪一?日|何时|什么时候|时间|多久|几时|多长时间|时长|哪年'),('时间','定于','改至','安排在','开始','截止','上午','下午','分钟','小时','结束','开放','提前','推迟','天后','点半','傍晚','日期','改在')),
(re.compile('谁|哪位|人名|哪个人|什么人|找哪|联系人'),('负责人','负责','联系人','联系','带领','带队','负责的','接手','指导','讲解','担任','带来','主持','老师','交给','由','找','叫')),
(re.compile('多少|几[个张名组天人次台件本套把元箱块种]'),('合计','共计','一共','总共','数量','人数','预算','费用','上限','不得超过','限额')),
(re.compile('用什么|什么材料|哪种|什么做|什么工具|用的是什么|什么东西'),('使用','采用','选用','材料','做成','工具','改用','制成','换成','原料','借助')),
(re.compile('为何|原因|为什么|怎么会'),('缘于','因为','由于','原因','为了','导致','避免','为防')),
)
def cues(q):
    for p,words in _CUE:
        if p.search(q):return words
    return ()


_ASK=re.compile(r'谁|何时|几|哪|多少|为什|怎么|怎样|什么|为何|何处|能否|可否|是啥|多久|多长|如何|多晚|多远|叫啥|能不能|是否|吗|要不要|啥|怎么回事')
_PARTS=re.compile(r'[^，,。；;！!？?\n]+')
def focus_clause(q):
    parts=_PARTS.findall(_DATE.sub(' ',q))
    if not parts:return q
    asks=[x for x in parts if _ASK.search(x)]
    if not asks:return parts[-1][-30:]
    target=max(asks,key=lambda x:len(x)-10*x.count('我记得'))
    idx=parts.index(target)
    if len(target)<9 and idx and len(parts[idx-1])<30:target=parts[idx-1]+' '+target
    return target[-30:]
