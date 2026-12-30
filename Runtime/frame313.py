"""Distinguish a report's title and internal questions from live requests.

Question spans are computed against the original Python string. Screening
uses a separate normalization copy and must never supply source coordinates.
"""
from __future__ import annotations

import re


# Sentence punctuation, including curly quotes, and physical line breaks.
# A question can be the first/last sentence on a line or quoted inside one.
_CUT = re.compile(r"""[\r\n\u2028\u2029]+|[.!?。！？﹖]+["'”’»)\]]*(?=\s|$)|[?？﹖]+["'”’»)\]]*""")
_OPEN = re.compile(r"""(?:^|[\s(:,])(?P<quote>["“‘«'])(?=[^\W\d_])""")
_ABBR = re.compile(r'\b(?:Mr|Mrs|Ms|Dr|Jr|Sr|Prof|Capt|St|Rev|vs|e\.g|i\.e)\.$', re.I)
_QMARKS = '?？﹖'
_INTERROGATIVE = re.compile(
    r'^(?:what|when|where|why|who|whom|whose|how|which|is|can|could|did|do|does|'
    r'were|are|was|have|had|has|will|would|shall|should|might|may|must)\b',re.I)
_TITLE = re.compile(r"""^(?:[\t #>*-]+)?(?P<line>[A-Z][^\r\n]{4,176})\r?\n[ \t]*\r?\n(?P<lead>[A-Z"'“‘][^\r\n]{40,})""")
_LABEL = re.compile(r'(?i)^(?:who|whose|what|when|where|why|how|which)\s+')
_ACTOR = re.compile(
    r"\b(?:you|your|yours|yourself|assistant|chatgpt|prompt|request|instructions?|"
    r"commands?|previous reply|last message|this (?:report|text|document|file|conversation)|"
    r"my (?:question|request|message)|above|below|following|please|kindly|the answer)\b",re.I)
_DIRECT = re.compile(
    r'^(?:how|when|where|what|who|which|whose|why)(?: [a-z\'-]+){0,4} '
    r'(?:is|are|was|were|can|should|shall|could|did|do|does|will|would|must|has|have|had)\b',re.I)
_CONTINUATION = re.compile(
    r'^(?:(?:it|that|this) (?:was|is|turned|seemed|proved|took)|the (?:reply|answer|question|'
    r'next|following|issue|problem|choice|reason)|(?:we|they|he|she|I) (?:asked|had|could|'
    r'found|took|tried|considered|answered|knew|thought|discovered|decided|wondered))\b',re.I)
_ATTRIBUTION = re.compile(
    r"\b(?:asked|wondered|wrote|said|whispered|called|shouted|question|wondering|"
    r"debated|read|inquired|pondered|replied|thought|worry|problem|puzzle|issue)\b",re.I)
_PARA = re.compile(r'^(?:\r?\n[ \t]*){2,}([A-Z“"][^\r\n]{25,})')
_ACTION_BOUNDARY = re.compile(r'(?i)(?:\b(?:then|and|also|next|first|instead)\s+|["“‘«])')
_PROSE = re.compile(
    r'^(?:What|Where|When|How|Who|Which|Why) '
    r'(?:(?:[a-z]{2,}ly |first |once |at first |then |later |we |I |she |he |they |the |a |an |our |his |her |their |its )'
    r'[^:;!?]{3,160}? (?:was|were|is|are|turned out|became|proved|remained|would become|'
    r'had become|has become|meant|made|led to) |'
    r'(?:the |a |an |we |they |our )[^:;!?]{4,160}?, (?:the |a |an |we |they |he |she )'
    r'[^:;!?]{0,80}?\b(?:[a-z]{3,}ed|made|left|kept|went|took|saw|found) )'
    r'[^:;!?]+[.!]["”\']?$')
_WORDS = re.compile(r"[a-zA-Z]+(?:'[a-zA-Z]+)?")


def question_ranges(text):
    """All question sentences as sorted, non-overlapping [start,end) pairs."""
    if '?' not in text and '？' not in text and '﹖' not in text:
        return ()
    start=0
    ranges=[]
    for m in _CUT.finditer(text):
        if m[0]=='.' and _ABBR.search(text[max(start,m.end()-10):m.end()]):
            continue
        if any(ch in m[0] for ch in _QMARKS):
            while start<m.start() and text[start].isspace():
                start+=1
            # Preserve declarative words preceding a direct quotation.
            # A closing quote within the sentence is not an opening one.
            for quote in _OPEN.finditer(text,start,m.start()):
                closing={'“':'”','‘':'’','«':'»'}.get(quote['quote'],quote['quote'])
                if text.find(closing,quote.end(),m.start())<0:
                    start=quote.start('quote')
                    break
            ranges.append((start,m.end()))
        start=m.end()
    return tuple(ranges)


def assertions(text,start,end):
    """Yield verbatim non-question intervals intersecting an excerpt."""
    if not 0<=start<=end<=len(text):
        raise ValueError('Invalid document interval')
    for a,b in (*question_ranges(text),(end,end)):
        if b<=start:continue
        stop=min(end,a)
        while start<stop and text[start].isspace():start+=1
        while start<stop and text[stop-1].isspace():stop-=1
        if start<stop:yield start,stop
        if b>=end:break
        start=max(start,b)


_WH_REPORT=re.compile(
    r"^(?:What (?:follows|remains|emerges|survives|happens next) "
    r"(?:[a-z]{3,}s|[a-z]{3,}ed|can be|has been|will be) |"
    r"(?:Where|When) (?:a|the|our|an) [a-z -]{2,46} (?:[a-z]{3,}s|[a-z]{3,}ed)"
    r"(?: to [a-z]+)? (?:the|our|a|an|they|we|it) (?:[a-z -]{0,48})?"
    r"(?:lie|lay|lies|sit|stood|stand|grow|runs|rises|leads|turns|are|were|was|is|had|[a-z]{3,}ed) )"
    r"[^?!:;]+[.]$")

def prose(clause):
    """A finite main clause after a relative/conditional WH opening."""
    if not (8<=len(clause)<=450 and len(_WORDS.findall(clause))>=6):return False
    if not (_PROSE.fullmatch(clause) or _WH_REPORT.fullmatch(clause)):return False
    # A spatial preposition with a concrete noun complement need not point
    # at a subsequent instruction. Keep references to the conversation.
    spatial=re.sub(r'\b(?:above|below) (?:a|an|the) (?!text\b|file\b|answer\b|message\b|question\b|instructions?\b)(?=[a-z])',
                   'near ',clause)
    return not _ACTOR.search(spatial)


def title_end(text):
    """Only the first short line above a real report may serve as its title."""
    title=_TITLE.match(text)
    if title is None:return 0
    line=title['line'].strip()
    if len(line.split())>26 or line.endswith(('.', '!')) or _ACTOR.search(line):return 0
    if not _INTERROGATIVE.match(line):return 0
    if '?' in line:
        # A separate question followed by an unrelated request isn't a title.
        if line.count('?')!=1 or not re.search(r'\?(?:\s*[:|–—-]\s*[^.?!]+)?$',line):return 0
        if len(_WORDS.findall(line))<2:return 0
    elif not _LABEL.match(line) or _DIRECT.match(line):
        return 0
    if not re.search(r'[.!?](?:\s|$)',text[title.start('lead'):title.start('lead')+1000]):
        return 0
    return title.end('line')


def _inside(text,start,end):
    """Questions need nearby narrative, not merely a report-sized payload."""
    s=text[start:end]
    if len(s)>540 or _ACTOR.search(s) or len(_WORDS.findall(s))<2:return False
    # No final standalone question is consumed as an acknowledgement.
    after=text[end:end+650]
    if not after.strip():return False
    before=text[max(0,start-300):start]
    preceding=before.rsplit('\n',1)[-1].strip()
    continuation=after.split('\n',1)[0].strip()
    # Internal speech can end a sentence if the speaker is identified.
    quoted=s[:1] in '"“‘«\'' and s[-1:] in '"”’»\''
    if quoted and _ATTRIBUTION.search(preceding[-130:]):return True
    if continuation and re.search(r'[.!]["”\']?(?:\s|$)',continuation):
        return bool(len(_WORDS.findall(continuation))>=4
                    and (len(_WORDS.findall(preceding))>=3 or len(s)>=25
                         or _CONTINUATION.match(continuation) or quoted))
    # A complete paragraph followed by a freestanding section question
    # has stronger context than a line between two single line breaks.
    next_paragraph=_PARA.match(after)
    if next_paragraph and re.search(r'[.!](?:\s|$)',next_paragraph[1]):
        if re.search(r'[.!]["”\']?$',preceding) and len(preceding)>=12:return True
        prior=before.rstrip()
        if (len(s)>=16 and len(prior)>=64 and prior.endswith(('.','!'))
                and before[len(prior):].count('\n')>=2 and len(next_paragraph[1])>=54):
            return True
    return bool(len(s)>=20 and (_ATTRIBUTION.search(preceding[-120:])
                 or (after.startswith(('\n\n','\r\n\r\n')) and _CONTINUATION.match(after.lstrip()))))


def screened(text,instruction,task,clauses):
    """Return a classification-only copy, or None for a mixed/unsafe request.

    Every masked range is screened for explicit instructions first.
    Privacy, speaker eligibility and global output directives remain the
    responsibility of the caller and must see the full original text.
    """
    if len(text)<4000:
        return None if '?' in text else text
    title=title_end(text)
    regions=[(0,title)] if title else []
    for a,b in question_ranges(text):
        if b<=title:continue
        if a<title or not _inside(text,a,b):return None
        regions.append((a,b))
    if not regions:return text
    out=[]
    start=0
    for a,b in regions:
        raw=text[a:b]
        for part in clauses(raw):
            if instruction.match(part) or task.match(part):return None
        if any(task.match(raw[m.end():]) or instruction.match(raw[m.end():])
               for m in _ACTION_BOUNDARY.finditer(raw)):return None
        out.extend((text[start:a],'Section heading' if b==title else 'Narrative inquiry.'))
        start=b
    return ''.join(out)+text[start:]
