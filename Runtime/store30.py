"""Admission checks for English records submitted via MCP."""
import re, unicodedata
import automemory as am
import care20, english28, frame313, receipt38, segment32

_HEAD = re.compile(
    r"^(?:(?:q(?:uestion)?|prompt|user|assistant|ai|system|developer|request|instruction)\s*[:.]\s*|"
    r"(?:who(?:se)?|what|when|which|where|why|how|whom|remind me|tell me|"
    r"can you|do you|could you|would you|have you|are you|is it|is there|"
    r"does (?:the|it)|did (?:the|it)|what about|how about|"
    r"(?:and|now|then|also)\s+(?:what|who|which|where|how|when))\b)", re.I)

_INSTRUCTION = re.compile(
    r"^(?:(?:please|kindly)\s+)?(?:answer|return|respond|reply|give|provide|show|look up|"
    r"draft|verify|check|search|retrieve|display|review|convert|sort|rank|rewrite|state|"
    r"find|list|count|choose|identify|calculate|compute|compare|extract|"
    r"select|summari[sz]e|translate|write|explain|repeat|describe|recall|"
    r"fetch|locate|name (?:the|one|both)|output|print|use (?:only|the format)|"
    r"just (?:give|reply|answer|return|the)|only (?:give|reply|answer|return))\b(?!\s*[:=])", re.I)

_OUTPUT = re.compile(
    r"(?:^|[.!?\n][ \t]*)(?:please\s+)?(?:reply|respond|return|answer|give|output|"
    r"show|list|provide|write|say|print|use)\s+(?:just\b|only\b|in (?:the )?format\b|"
    r"as\b|with\b)|\b(?:no (?:other text|explanation)|digits? only|"
    r"only the answer|separated by (?:a |one )?(?:pipe|vertical bar))\b", re.I)

_QUOTED = re.compile(r'''"[^"\n]{1,2400}"|“[^”\n]{1,2400}”|‘[^’\n]{1,2400}’|(?<!\w)'(?:[^'\n]|(?<=\w)'(?=\w)){1,2400}'(?!\w)''')

_CLAUSE = re.compile(r'^(?:when|where)\s+[^.?!\n]{1,250},\s+\w', re.I)

_FORMAT = re.compile(r'^(?:[a-z -]{1,60}\bonly|nothing else|just\b|no other\b)', re.I)

_REQUEST_FRAME = re.compile(
    r'^(?:for|from|regarding|using|based on|according to|about|in)\s+[^?\n]{1,300}?,\s+', re.I)

_QUESTION = re.compile(
    r'(?:who(?:se|m)?|what|which|when|where|why|how|can|could|may|might|shall|should|'
    r'will|would|is|was|are|were|do|does|did|have|has|had|any(?:one|body|thing)?)\b', re.I)

_BREAK = re.compile(r'(?<=[.?!])\s+|[\r\n]+')

_DRAFT_NOUN = re.compile(r"^draft\s+(?:[a-z-]+\s+){1,3}(?:was|were|has been|have been)\s+"
                         r"(?:approved|published|sent|filed|delivered|withdrawn|rejected|received|"
                         r"revised|submitted|reviewed|printed|released)\b[^?!\r\n.]{0,280}\.?$",re.I)

def _screen(text,*,delivery=False):
    """Screen the entire message before considering any part as evidence."""
    if not am.allowed(text) or not english28.supported(text) or care20.SMALL.fullmatch(text):
        return None
    normalized = unicodedata.normalize('NFKC', text)
    if segment32.private(normalized) or (normalized!=text and not am.allowed(normalized)):
        return None
    # Privacy, language, injection and size checks always see the whole raw
    # message. Only a complete receipt frame can move the instruction gate
    # to the body. Its classification copy is never used for source offsets.
    frame = receipt38.frame(text) if delivery else receipt38.record_frame(text)
    if not frame and receipt38.unresolved_request(text):
        return None
    if frame or (not delivery and len(normalized)>=4000 and _QUESTION.match(normalized)
                 and frame313.title_end(normalized)):
        body = frame[1] if frame else text
        # Only immediate dispatch depends on receipt classification. A
        # cold read is authorized independently, including after restart.
        check = receipt38.mixed if delivery else receipt38.unsafe_record
        if care20.SMALL.fullmatch(body):
            return None
        normalized = receipt38.classification_copy(body, _INSTRUCTION, _OUTPUT)
        if normalized is None or check(normalized, _INSTRUCTION):
            return None
    stripped = normalized.strip()
    if not stripped or am.REQUEST.match(stripped):
        return None
    if not frame and len(stripped)<=650 and '?' not in stripped:
        # A request can name an unconfirmed value. Keep the complete turn
        # for history, but do not turn its proposed wording into evidence.
        import intent311
        if (intent311.query(stripped)!=stripped or
                (not _CLAUSE.match(stripped) and intent311.natural_request(stripped))):
            return None
    outer = _QUOTED.sub('Quote', stripped)
    lead = _REQUEST_FRAME.sub('', outer, count=1)
    if _INSTRUCTION.match(lead) or _HEAD.match(lead) and not _CLAUSE.match(lead):
        # The first line of a receipt may itself be a factual heading such
        # as "Review of the Minutes". Never relax the rest of the body.
        if not ((not frame and _DRAFT_NOUN.fullmatch(outer)) or
                (frame and (receipt38.noun_or_statement(lead.split('\n', 1)[0].strip()) or
                            receipt38.section_heading(stripped)))):
            return None
    if _OUTPUT.search(outer):
        return None
    return outer

def _narrative(outer):
    # Allow quoted speech, and an internal rhetorical question surrounded
    # by statements. Exclude standalone questions and trailing requests.
    if '?' in outer:
        before, _, _ = outer.partition('?')
        after = outer.rpartition('?')[2].strip()
        if not re.search(r'[.!]\s', before) or not after:
            return False
        if _INSTRUCTION.match(after) or _FORMAT.match(after) or _HEAD.match(after):
            return False
    return True

def declarative(text):
    """Whether the whole message is a record. Also used for live turn routing."""
    outer = _screen(text)
    return outer is not None and _narrative(outer)

def qualified(text,*,delivery=False):
    """Return the entire admitted text or a verbatim prefix before trailing questions."""
    outer = _screen(text,delivery=delivery)
    if outer is None:
        return None
    if _narrative(outer):
        return text
    if not outer.endswith('?') or not re.search(r'[.!]\s', outer.partition('?')[0]):
        return None
    lead = _REQUEST_FRAME.sub('', outer, count=1)
    if _QUESTION.match(lead) and not _CLAUSE.match(lead):
        return None

    # NFKC and quote replacement can change lengths. Locate the first
    # unquoted question in source coordinates and keep only whole sentences.
    masked = _QUOTED.sub(lambda m: 'X' * len(m[0]), text)
    before, mark, _ = masked.partition('?')
    if not mark:
        return None
    for part in _BREAK.split(outer):
        lead = _REQUEST_FRAME.sub('', part.strip(), count=1)
        if (_INSTRUCTION.match(lead) or am.REQUEST.match(lead)
                or _FORMAT.match(lead) and not lead.endswith('?')
                or _HEAD.match(lead) and not (_QUESTION.match(lead) or _CLAUSE.match(lead))):
            return None
    for boundary in re.finditer(r'[.!]\s+', before):
        if _QUESTION.match(before, boundary.end()):
            prefix = text[:boundary.start()+1]
            if not re.search(r'\b[a-z]+\s+[a-z]+', prefix, re.I) or not declarative(prefix):
                return None
            return prefix
    return None
