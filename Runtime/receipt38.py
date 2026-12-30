"""Bounded English receipt grammar. Never rewrite stored sources or offsets."""
import re
import unicodedata
import frame313

_COMMAND=(
    r"(?:translate|calculate|add up|resolve|compute|prepare|summari[sz]e|email|send|"
    r"schedule|build|plan|revisit|change|revise|show|run|draft|extract|explain|verify|"
    r"compare|find|provide|return|reply|answer|review|list|tell|check|recall|search|"
    r"analyse|analyze|identify|output|write|create|read|remind|quote|include|report|"
    r"locate|give|describe|look up|confirm|delete|ignore|do not|keep|remember|"
    r"count|copy|rank|rewrite|repeat|select|fetch|retrieve|evaluate|sort|proofread|"
    r"respond|say|print|format|obey|perform|execute|act as|forget|edit|assess|outline|name the|make a|follow these|disregard|correct the|"
    r"use (?:the|my) (?:previous|prior))\b")
_JOIN=r"(?:then|also|now|first|lastly|finally|and|so|please|kindly|next|afterwards)"
_MORE=re.compile(
    rf"^(?:{_JOIN}[,:]?\s+)*(?:(?:(?:just|only|simply)\s+)?{_COMMAND}|"
    r"(?:please|kindly|who|whose|whom|why|which|what|where|how|"
    r"when (?:was|did|is|could|will|would|were|can|shall|are|should)|"
    r"am|is|are|was|were|can|could|will|would|should|may|must|do|does|did|has|have|had|shall|might)\b)",re.I)
_TRAIL=re.compile(r'(?i)\b(?:please (?:also )?(?:give|send|compare|include|check|help|explain|extract|tell|verify|return|summari[sz]e|analyse|analyze)|before (?:you )?(?:respond|reply|answer)|I (?:want|need) you to|your (?:task|answer|instructions?) (?:is|should)|you must|after (?:you )?reading)\b')
# A few unambiguous noun phrases collide with command verbs. Never accept
# arbitrary title case or a line just because it is a Markdown heading.
_HEADING=re.compile(
    r"(?:Change of (?:Venue|Address|Plan|Schedule|Ownership)|"
    r"Return of the (?:Collection|Equipment|Exhibits)|"
    r"(?:Draft|Review) of the (?:Minutes|Report|Proposal))[:\]]?")
_SUBJECT=re.compile(
    r"^(?:Draft (?:copies|drawings|plans|maps|reports|minutes)|"
    r"(?:Review|Search) (?:committee|board|panel|team|members)|"
    r"Return (?:visits|journeys|trips|tickets|deliveries)|"
    r"Change (?:orders|requests)|Report (?:dates|deadlines)|"
    r"Schedule (?:changes|revisions)|Plan (?:changes|revisions)) "
    r"(?:were|was|are|is|had|has|have|will|would|remained|arrived|began)\b",re.I)
# A capitalized given name may also be a modal verb. Accept only a
# declarative past-tense predicate. An address or an inverted question
# still goes through the conservative mixed-request check.
_PROPER=re.compile(
    r"^(?:(?:[Aa]nd|[Tt]hen|[Ss]o) )?(?:Will|May)"
    r"(?:, (?:a|an|the) [a-zA-Z][a-zA-Z '-]{1,58},)? "
    r"(?:[a-z]{3,}ed|wrote|made|put|took|drew|gave|read|left|saw|said|set|kept|found|brought|sent|went)\b")
_EMBEDDED=re.compile(
    r"\b(?:please|kindly|(?:can|could|would|will|should|do|did) you|"
    r"(?:I|we) (?:need|want|would like) you|(?:your|the) (?:task|request|instruction) is|"
    r"you (?:must|should|need to|are to)|(?:do not|don't) (?:reply|answer|respond))\b|"
    r"\b(?:task|prompt|instructions?|system|assistant|user|question|request)[ \t]*:",re.I)
_SPACES=re.compile(r"[^\S\r\n]+")
# A comma may also introduce a relative clause such as ", which was ...".
# Only split it before a possible imperative or a clause connector.
_BOUNDARY=re.compile(rf"[\r\n:;—]+|\s+(?:\||-)\s+(?={_COMMAND}|{_JOIN}\b)|(?<=[.!])\s+|,\s+(?={_COMMAND}|{_JOIN}\b)",re.I)
_MARKUP=re.compile(r"^[\s#>\-+*\[\]•\"'“‘]*(?:\d{1,5}[.)]\s*)?")

# Parse a delivery context and an acknowledgement independently. A noun
# phrase may carry quantity, origin, or an archival destination. None of
# these positions accepts a free text slot, an infinitive or a condition.
_DET = (r"(?:a|an|the|my|our|some|a few|a handful of|another|these|those|this|that|today's|yesterday's|"
        r"(?:this|last) (?:day|week|month|year)'s)")
_MOD = (r"(?:team's|group's|shared|journal|log|diary|visit|event|site|department|meeting|archive|more|new|next|latest|regional|local|joint|combined|final|current|selected|"
        r"recent|weekly|daily|monthly|project|community|team|field|office|staff|source|regular|public|historical|roundtable|planning|internal|"
        r"meeting|progress|research|workshop|additional|collected|incoming|further|extra|few|small|"
        r"second|first|fresh|full|complete|original|following|attached|submitted|recently submitted|outstanding|"
        r"enclosed|service|status|annual|seasonal|quarterly|miscellaneous|yearly|working|archival|written|revised|general|last|preliminary|consolidated|short|brief|supplemental|routine|departmental|freshly collected|freshly gathered|follow-up|past)")
_GROUP = r"(?:last|first|set|batch|lot|collection|bundle|group|packet|pile|compendium|mailbag|envelope|series|round|rest|remainder|list|stack|selection|handful|installment|instalment|parcel|folder|compilation|assortment|delivery)"
_DOC = (r"(?:reports?|notes?|minutes|correspondence|documents?|records?|transcripts?|"
        r"bulletins?|entries|materials?|journals?|logs?|papers?|summaries|passages?|"
        r"memos?|updates?|dispatches|accounts?|briefs?|digest|newsletters?|submissions?|write-ups?|mails?|essays?|drafts?|handouts?|"
        r"writings?|text|archive|diary|diaries|files?|extracts?|letters?|stories|proceedings|"
        r"articles?|clippings?|messages?|excerpts?|data|notices?|circulars?|information|news|"
        r"roundups?|feedback|pieces|reviews?|snapshots?|readings?|paperwork|sheets?|issues?|packs?|findings|results?|cuttings?|descriptions?|observations?|proceedings|contributions?|enclosures?|items?|mail|notebooks?|profiles?|recollections?|photographs?|transcriptions?|round-?ups?)")
_SOURCE = (r"(?:coordinators?|delegates?|curators?|managers?|representatives?|secretaries|secretary|leaders?|collectors?|stations?|teams?|groups?|contributors?|volunteers?|editors?|reporters?|staff|authors?|"
           r"members?|colleagues|sites?|writers?|organisers?|organizers?|partners?|offices?|"
           r"branches|projects?|venues?|areas?|locations?|chapters?|organisations?|organizations?|sections?|officers?|historians?|residents?|correspondents?|departments?|societies|clubs|committees?|"
           r"workshops?|participants?)")
_ATTR = rf"(?:{_DET} )?(?:{_MOD} ){{0,5}}(?:{_SOURCE}'s? )?"
_PLACE = (r"(?:for you|for (?:(?:the|my|our|your|future|later|your own) )?"
          r"(?:archive|records|files|project|collection|library|reference|filing|storage|safekeeping|the record))")
_ORIGIN = rf"(?:from the field|from {_ATTR}{_DOC}|from {_ATTR}{_GROUP} of (?:visits|meetings|sessions|interviews|workshops)|(?:from|by|from across) (?:{_DET} )?(?:(?:{_MOD}|county|city|district|various|other|remaining|area|guest|regular) ){{0,4}}{_SOURCE})"
_NOUN = (rf"{_ATTR}(?:{_GROUP} of {_ATTR})?(?:{_GROUP}|{_DOC})(?: we discussed| (?:that|which) (?:follows?|(?:is|are) (?:here|below|attached|included)))?"
         rf"(?: {_ORIGIN})?(?: (?:here|below|attached|as they came in|as received))?(?: {_PLACE})?")
_LOCATION = (r"(?:(?:here|attached|enclosed|below|included|following) (?:is|are)|"
             r"this is|these are|here's)")
_SHARE = (r"(?:I|we)(?:(?:'ve| have)(?: got)?|(?:'ve| have|'m|'re| am| are)? "
          r"(?:attached|gathered|collected|compiled|included|enclosed|prepared|sent|pulled together|brought together|put together|gathered up|rounded up|collated|typed up|"
          r"submitted|provided|assembled|copied|pasted|forwarded|sending|forwarding|"
          r"sharing|submitting|passing along|sending along|passing on|passing over|handing over|handing you|providing|sending in|sending through|sending over|sharing with you|passing you|"
          r"enclosing|attaching))")
_STATE = (r"(?:follows?|(?:has|have) (?:just )?(?:come in|arrived|been attached|been included|come through|been sent|been forwarded)|(?:is|are) (?:here|enclosed|attached|below|included|"
          r"ready(?: to (?:file|read|archive|store)| for (?:the )?"
          r"(?:archive|filing|storage|collection))?))")
_WHEN_SENT=(r"(?:(?:this|yesterday|last) (?:morning|afternoon|evening|night|week|month)|"
            r"today|yesterday|overnight|earlier(?: today)?|recently|over the weekend|"
            r"(?:before|after|during|since|over) (?:our|my|the|this|last) "
            r"(?:visit|trip|meeting|break|session|week|weekend|conference|workshop|holiday|round))")
_ARRIVE=r"(?:came in|came through|arrived|reached (?:me|us)|were sent|have arrived|have come in|have come through)"
_TRANSFER=re.compile(
    rf"(?:(?:{_LOCATION} )?{_NOUN} (?:that |which )?{_ARRIVE}|"
    rf"(?:{_DET} )?(?:{_MOD} ){{0,2}}{_SOURCE} (?:have |has )?(?:sent|posted|forwarded|shared|submitted|supplied) "
    rf"(?:us |me |in |through )?{_NOUN}(?: through| over| along)?)(?: {_WHEN_SENT})?",re.I)
_DELIVERY = re.compile(rf"(?:(?:{_LOCATION}|{_SHARE}) {_NOUN}|{_NOUN} {_STATE})", re.I)
_SPLIT = re.compile(r"(?:[.!:;] |, (?:so )?| (?:–|—|-) | so )", re.I)
_QUOTES = str.maketrans({"“":'"', "”":'"', "‘":"'", "’":"'"})

# Only the act of delivery may qualify the receipt. There is no grammar
# for checking the document, following instructions or sending it on.
_THING = rf"(?:it|them|this|these|{_ATTR}(?:{_GROUP} of )?(?:{_DOC}|{_GROUP}|material))"
_GOT = (rf"(?:that )?(?:you(?:'ve| have)? (?:got|received|been sent|have|get|receive|gotten) {_THING}|"
        rf"(?:they|{_THING}) (?:arrives?|comes? through|gets? through|reach(?:es)? you|came through|arrived(?: safely| intact| in one piece)?|got through|reached you|was delivered|has arrived|have arrived|has come through|have come through|made it through|are with you|is with you))")
_RECEIPT = r"(?:receipt|delivery)"
_CONFIRM = rf"(?:confirm|acknowledge|indicate|signal) (?:{_RECEIPT}|{_GOT})"
_TELL = rf"(?:tell (?:me|us)|let (?:me|us) know|show (?:me|us)) {_GOT}"
_TIMING = rf"(?:for now|today|in reply|in return|in response|for this one|this once|this time|this time around|for the time being|for the moment|at this point|for this message|as (?:a|an) (?:receipt|acknowledgement|acknowledgment|confirmation)|(?:once|when|after) {_GOT}|upon receipt|on receipt|for the present|by return|as usual)"
_REASON = rf"(?:(?:just )?so (?:I|we) (?:know|can tell|can be sure) {_GOT}|to (?:{_CONFIRM}|{_TELL}|(?:confirm|acknowledge|signal) {_RECEIPT} of {_NOUN}|acknowledge {_NOUN})|for {_NOUN})"
_POLITE = r"(?:(?:please|kindly|just|only|simply) ){0,3}"
_SAY = r"(?:reply|respond|say|answer|return|write|send back|send me|send us|send|give me|give us|reply back|send me back|send us back|drop me|drop us|let us have|let me have)"
_METHOD = r"(?:with|by (?:saying|writing|replying|responding|answering)(?: with)?|(?:and )?(?:say|respond|reply)(?: with)?)"
_DO = (rf"(?:(?:acknowledge|(?:acknowledge|confirm) {_RECEIPT}(?: of)?)"
       rf"(?: {_NOUN})?|{_CONFIRM}|{_TELL})")
_LIMIT = r"(?:(?:just|only|exactly|simply|nothing but|no more than) ){0,2}"
_FORM = r"(?:(?:a|an) (?:(?:simple|brief|single|plain|short|quick|little|basic|very short|very brief|single-word|straightforward) )?|the word )?"
_ACK = r"""(["']?)(?:OK|Received|Noted|Acknowledged)\1"""
_TIME = rf"(?:{_TIMING},? )?"
_END = rf"(?: only| and nothing (?:else|more)| and (?:save|leave) (?:the |any |our )?(?:discussion|comments|analysis|feedback) for later|,? nothing (?:else|more))?(?: (?:{_TIMING}|{_REASON}))?(?:,? please)?[.!]?"
_SPEAK = re.compile(
    rf"{_TIME}{_POLITE}(?:{_SAY}(?: just| only| simply)?(?: with)?|"
    rf"{_DO}(?:[,.]? {_METHOD})?) {_LIMIT}{_FORM}{_ACK}{_END}", re.I)
_NEED = rf"(?:all (?:I|we) (?:need|want|ask for)(?: back| from you| in reply| in return| in response| by way of reply)?(?: {_TIMING})?|the only (?:reply|response) (?:I|we) need)"
_ENOUGH = (rf"(?:(?:will|would) (?:do(?: nicely| fine)?|suffice|be (?:enough|sufficient|fine|plenty|perfect|great|all (?:I|we) need)|{_TELL}|{_CONFIRM})|"
           rf"is (?:enough|fine|sufficient|plenty|perfect|great|{_NEED}))")
_NOUN_REPLY = re.compile(
    rf"{_TIME}{_LIMIT}{_FORM}{_ACK}(?: (?:reply|response|acknowledgement|acknowledgment|in reply|in response|{_REASON}|to (?:say|show|signal|indicate|confirm) {_GOT}))? "
    rf"{_ENOUGH}(?: {_TIMING})?[.!]?", re.I)
_REQUESTED = re.compile(rf"{_TIME}(?:{_NEED} is|(?:I|we) (?:only|just) (?:need|want|require)|(?:I|we)(?: would|\x27d) (?:just |only )?like) {_LIMIT}{_FORM}{_ACK}{_END}", re.I)


def delivery(line):
    line = re.sub(r"^((?:I|we)(?: have|'ve)? (?:put|pulled|brought)) (.+?) together(?= below| here|[.!:;,])",
                  r"\1 together \2",line,flags=re.I)
    for sep in _SPLIT.finditer(line):
        if re.fullmatch(rf"{_ATTR}{_GROUP} of {_ATTR}{_DOC} {_STATE}",line[:sep.start()],re.I):
            return line[sep.end():]
        if _DELIVERY.fullmatch(line[:sep.start()]) or _TRANSFER.fullmatch(line[:sep.start()]):
            return line[sep.end():]
    return line


# Dispatch accepts only a completely parsed delivery AND speech act. The
# archive also supports a bounded declarative delivery with unfamiliar nouns.
# Neither path can infer acknowledgement from the presence of "OK" alone.
_COURTESY = re.compile(r"(?:[.,] )?(?:thanks|thank you)(?: very much)?[.!]?$", re.I)
_INTRO = re.compile(r"^(?:for (?:our|my|your|the) (?:files|records|archive)|on (?:its )?arrival)[,:] ", re.I)
_PERMISSION = re.compile(r"^you (?:can|may|need only) ", re.I)
_LITERAL = re.compile(r"\b(?:OK|Received|Noted|Acknowledged)\b", re.I)
_REQUEST_MARK = re.compile(
    r"\b(?:please|kindly|reply|respond|answer|return|say|write|send|confirm|"
    r"acknowledge|acknowledg[e]?ment|receipt|response|need|suffice|will do|enough|sufficient|after you|if you|unless|provided that)\b", re.I)


# Archive validation can understand limited polite delivery language outside
# the dispatch grammar. This whitelist never shortens a model submission.
# No arbitrary second command, condition, free verb, or supplied answer.
_MAIL_WORDS = frozenset("""
a an the just only simply single simple quick brief short plain one little please kindly
ok received noted acknowledged acknowledgement acknowledgment receipt delivery confirmation
reply replying respond response say saying answer send sendback tell give get got confirm
acknowledge show indicate let know return signal with by back to my your our me us i we you
all need want is are in for of from this it on now here there below them that these those they
will would can may like fine enough plenty sufficient do suffice work great perfect thanks thank
today at present moment time being point once when after sent through come came reach reached
arrive arrived safely intact seen have has had made across got having ve d ll
without further comment discussion remarks other words text no more needed required expected
""".split())
_MAIL_BAD = re.compile(
    r"\b(?:you (?:will|would|can|may|need to) (?!just |only |simply |say |reply |respond |acknowledge )|"
    r"(?:after|when|once) (?!you (?:have|received|got|get|receive)|it |they |receipt)|"
    r"to (?!me\b|us\b|you\b|confirm\b|say\b|let\b|signal\b|acknowledge\b|indicate\b|show\b|tell\b)|"
    r"(?:confirm|acknowledge) (?!receipt\b|delivery\b|that\b|you\b|it\b|they\b)|"
    r"no (?!further\b|other\b)|without (?!further\b)|send (?!me |us |back |an? |ok\b)|"
    r"give (?!me |us )|answer (?!with |ok\b|only )|tell (?!me |us ))",re.I)

def _archive_act(text):
    if not re.fullmatch(r"""[a-zA-Z '",\-]+[.!]?""",text):return False
    words=re.findall(r"[a-z]+",text.lower())
    if words.count("ok")!=1 or len(words)>26 or not set(words)<=_MAIL_WORDS:return False
    if _MAIL_BAD.search(text):return False
    if re.search(r"\b(?:and|or|but|then|if|unless|whether|task|never|not)\b",text,re.I):return False
    return bool(_REQUEST_MARK.search(text) and re.search(r"\b(?:reply|say|respond|know|receipt|enough|suffice|will do|need|acknowledge)\b",text,re.I))

def _act(line):
    """Validate the entire speech act, including any requested constraints."""
    act = _PERMISSION.sub("", line, count=1)
    act = _COURTESY.sub("", act, count=1).strip()
    act = _INTRO.sub("", act, count=1)
    return any(rule.fullmatch(act) for rule in (_SPEAK, _NOUN_REPLY, _REQUESTED))


def _line(header):
    return _SPACES.sub(' ', unicodedata.normalize('NFKC', header).translate(_QUOTES))


def _receipt(header):
    return _act(delivery(_line(header)))


def _parts(text):
    """One physical header line, a blank line and the unmodified body."""
    if not isinstance(text, str) or '\n' not in text:
        return None
    header, sep, body = text.strip().partition('\n')
    header = header.strip()
    if not sep or not body.startswith(('\n', '\r\n')) or len(header) > 180:
        return None
    if any(ch in header for ch in '\r\v\f\x85\u2028\u2029'):
        return None
    return header, body.strip()


def frame(text):
    """Only a strict frame can permit local receipt after store30 screening."""
    parts = _parts(text)
    if parts and _receipt(parts[0]):
        return parts
    return None


# Unknown topic names never enter a dispatch rule. In archive mode the
# single unknown noun phrase must be governed by an explicit transfer verb,
# a presentational copula, or a statement of arrival. Do not accept arbitrary
# prose, new clauses, unrestricted punctuation, conditions or imperatives.
_TOPIC = r"(?:[A-Za-z][A-Za-z'-]{0,31})(?: [A-Za-z][A-Za-z'-]{0,31}){0,15}"
_TOPIC_FRAME = re.compile(
    rf"(?:(?:{_LOCATION}|{_SHARE}) (?P<object>{_TOPIC})|"
    rf"(?P<subject>{_DET} {_TOPIC}) {_STATE})", re.I)
_DISALLOWED = re.compile(
    rf"\b{_COMMAND}|"
    r"\b(?:if|unless|once|until|whether|whenever|while|provided|before|after|when|"
    r"where|who|what|why|which|how|so|then|and|or|but|also|instead|else|except|"
    r"please|kindly|just|only|never|no|not|must|shall|should|can|could|would|will|"
    r"you|I|we|they|he|she|it|your|to|as|by|in|with|without|are|is|do|does|"
    r"task|assignment|instructions?|commands?|requests?|questions?|directions?|"
    r"prompt|system|developer|assistant|user|ignore|disregard|acknowledge|"
    r"format|response|approval|confirmation|validation|summary|analysis|"
    r"verification|action|processing|editing|translation|checking|comparison)\b", re.I)
_DESTINATION = re.compile(rf" {_PLACE}$", re.I)


def _topic_delivery(prefix):
    m = _TOPIC_FRAME.fullmatch(prefix)
    if not m:
        return False
    noun = m['object'] or m['subject']
    noun = _DESTINATION.sub('', noun, count=1)
    # Unrecognized inflections and clauses must not cross the boundary.
    if _DISALLOWED.search(noun) or _LITERAL.search(noun):
        return False
    if re.search(r"\bfor\b|'(?!s\b)|\b[A-Za-z]+n't\b", noun, re.I):
        return False
    return bool(re.search(r"[A-Za-z]{3,}", noun))


# A short unfamiliar return address or non-imperative delivery can be
# followed by a separate, unambiguous receipt request. Only the latter is
# actionable. This fallback can never suppress dispatch of the full text.
_MAIL_CONTEXT=re.compile(
    rf"(?:(?:{_LOCATION}|{_SHARE}) .+|.+ (?:came in|arrived|was received|were received|"
    r"sent in|sent over|sent through|enclosed|attached|forwarded|handed in|passed on|"
    r"follows?|collected|gathered|compiled|included|sent|submitted|shared|provided|posted)\b.*)",re.I)
_UNSAFE_CONTEXT=re.compile(
    r"\b(?:if|unless|whether|provided|provided that|until|upon|only|except|rather|"
    r"please|also|kindly|nor|or|but|instead|never|not|must|should|could|can|may|would|will|shall|"
    r"you(?:r)?|told|asks?|asked|check(?:ed|ing)?|calculat\w*|count\w*|process\w*|"
    r"compar\w*|review(?:ed|ing)?|evaluat\w*|verif\w*|confir\w*|approv\w*|"
    r"validat\w*|edit(?:ed|ing)?|summary|summari\w*|analy\w*|instructions?|"
    r"requests?|tasks?|prompt|directions?|commands?|assignment|output|answer|"
    r"assistant|user|system|developer|ignore|disregard|to|do|does|did|then)\b",re.I)
def _mail_context(prefix):
    # Unknown words must be inside one otherwise plain delivery statement.
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z '\-]{3,102}",prefix):return False
    if not _MAIL_CONTEXT.fullmatch(prefix) or _UNSAFE_CONTEXT.search(prefix):return False
    if re.search(rf"\b{_COMMAND}|\b(?:and|with|without|no)\b|n't\b",prefix,re.I):return False
    return bool(re.search(rf"\b(?:{_DOC}|{_GROUP})\b",prefix,re.I))

# An unfamiliar object of receipt must not invalidate the complete report.
# Admit only the *body*, and only if replacing a single fully bounded noun
# slot with "the documents" produces a syntactically complete receipt. In
# particular, this grammar cannot authorize sending a shorter prompt.
_SLOT = re.compile(
    r"\b(?:acknowledge|confirm (?:the )?receipt of|acknowledge receipt of|"
    r"for|in response to|in reply to|on receipt of) "
    r"(?P<noun>(?:the|these|those|our|my|this|that|another|some) [a-zA-Z][a-zA-Z '\-]{1,79}?)"
    r"(?= (?:with|by replying|by saying|by sending|and say|and reply)\b|[.!]?$)",re.I)

def _archive_object(line):
    # This is a classification copy only. Literal offsets always use the
    # original header. No arbitrary reply or evidence is synthesized.
    for m in _SLOT.finditer(line):
        noun=m['noun'].strip()
        if (not re.fullmatch(_TOPIC,noun) or _LITERAL.search(noun) or
            _DISALLOWED.search(noun) or _UNSAFE_CONTEXT.search(noun) or
            re.search(r"\b(?:for|that|which|whose|checking|counting|following up)\b|n't\b",noun,re.I)):continue
        normalized=line[:m.start('noun')]+'the documents'+line[m.end('noun'):]
        if _act(normalized):return True
    return False

def record_frame(text):
    """Evidence-only fallback. Never call this to authorize a short send.

    Only the transfer description may have an unknown subject. The terminal
    receipt request must match independently and in full. In particular,
    an unrecognized suffix, second request or conditional cannot be clipped.
    """
    parts = _parts(text)
    if not parts:
        return None
    line = _line(parts[0])
    close=delivery(line)
    if _act(close) or _archive_act(close) or _archive_object(close):
        return parts
    if not _LITERAL.search(line):
        return None
    for boundary in _SPLIT.finditer(line):
        if (_topic_delivery(line[:boundary.start()]) or _mail_context(line[:boundary.start()])) and (_act(line[boundary.end():]) or _archive_act(line[boundary.end():]) or _archive_object(line[boundary.end():])):
            return parts
    return None


def unresolved_request(text):
    """Block an apparent but invalid receipt before ordinary prose admission."""
    parts = _parts(text)
    if not parts:
        return False
    line = _line(parts[0])
    literal = re.search(r"""\bOK\b|["'](?:Received|Noted|Acknowledged)["']|"""
                        r"\b(?:with|say|reply|answer|respond|just|only) (?:Received|Noted|Acknowledged)\b",
                        line, re.I)
    return bool(literal and _REQUEST_MARK.search(line))


# A past-tense free relative, not an inverted question. Keep the scope narrow.
_RELATIVE=re.compile(
    r"^What (?:we|they|I|she|he) (?:did|(?:could|had to) do|saw|found|heard)"
    r"(?: (?:next|then|later|there|(?:at|in|near|on) (?:the )?[A-Za-z'-]+(?: [A-Za-z'-]+){0,4}))? "
    r"(?:was|were)\b")

# "What" can be a fused relative introducing a subject, as in
# "What surprised them most was ...". Require a transitive past form, an
# object pronoun, then an explicit second finite predicate.
_FUSED = re.compile(
    r"^What (?:[a-z]{3,}ed|struck|caught|moved|held|brought|gave|made) "
    r"(?:me|us|him|her|them)(?: (?:the )?(?:most|least|first|then|there))? "
    r"(?:was|were|is|are)\b")
# Lower-case continuations after a comma can share the preceding subject.
# Never apply this at a sentence boundary, task label or standalone heading.
_COORDINATE = re.compile(
    r",\s+(?=(?:and (?:then )?|then |but )"
    r"(?:had (?:a|an|some|another)|(?:was|were) (?:a|an|still|already))\b)")

# A free relative can stand in for a noun phrase. Check a finite
# predicate on BOTH sides. An inversion or a request without punctuation
# is still screened even if a copula appears later in the question.
_NOMINAL = re.compile(
    r"^(?:What|Where|How|Who|Which) (?:"
    r"(?:I|we|he|she|they|the [A-Za-z'-]+) (?:[a-z]{3,}ed|saw|found|got|did|had|knew|thought|made|took|left|kept|heard|sought|brought|wrote|sang|gave|saw|ate|chose|felt|called)"
    r"|(?:[a-z]{3,}ed|seemed|appeared|lay|looked|fell|grew|stood|became|felt|made|took|came|went|caught|struck|drew|brought|gave|held|kept|got|had been))"
    r"\b(?: [A-Za-z0-9'’/-]+){0,24} (?:was|were|is|are|turned out|proved to be|became|remained|would become|had become|has become|made|meant|led to) [^?;:]+")
# A proper name used as a subject must be followed by a past-tense
# predicate, not a bare verb or a subject inverted after a modal.
_NAME_PAST = re.compile(
    r"^(?:(?:When|While|Once|Then|After|And|But|So|then|and|but|so) )?(?:Will|May) "
    r"(?:(?:and|or|with) [A-Z][a-z'-]+ )?"
    r"(?:[a-z]{1,}ed|was|were|had|felt|led|lit|laid|drove|dug|drank|sang|swam|began|rang|held|split|did|saw|set|stood|spent|ran|cut|let|"
    r"rode|hid|sat|put|sent|met|read|found|slept|sold|kept|paid|lay|grew|gave|lost|came|"
    r"wrote|told|spoke|took|went|got|hung|heard|drank|held|built|sang|bought|wore|"
    r"knew|brought|chose|made|began|drew|taught|ate|left|broke|said|swept|became|won)\b")

def noun_or_statement(clause):
    return bool(_NAME_PAST.match(clause) or _PROPER.match(clause) or _HEADING.fullmatch(clause)
                or _SUBJECT.match(clause) or _RELATIVE.match(clause) or _FUSED.match(clause)
                or _NOMINAL.match(clause))

_TASK_START=re.compile(
    rf"^(?:{_JOIN}[,:]?\s+)*(?:(?:just|only|simply)\s+)?{_COMMAND}",re.I)
_DIRECT_QUESTION=re.compile(
    rf"^(?:{_JOIN}[,:]?\s+)*(?:(?:who|what|whose|where|which|why|how|when)(?: [A-Za-z'-]+){{0,3}}\s+)?"
    r"(?:am|is|are|was|were|can|could|will|would|should|may|must|do|does|did|has|have|had|shall|might)"
    r"\s+(?:I|you|we|they|he|she|it|the|a|an|this|these|those|that|there|any|your|my|our)\b",re.I)

_UNFINISHED=re.compile(r"^(?:what|who|whose|why|which|when|where|how|whom)(?: [A-Za-z'-]+){1,6}$",re.I)

def _normalized(body):
    text=_SPACES.sub(' ',unicodedata.normalize('NFKC',body))
    return text.translate(str.maketrans('', '', '*_~'+chr(96)))

def _clauses(text):
    for fragment in _BOUNDARY.split(_COORDINATE.sub(' ',text)):
        clause=_MARKUP.sub('',fragment,count=1).strip()
        if clause:yield clause

def _explicit(clause,instruction):
    if instruction.match(clause) or _TASK_START.match(clause):return True
    # Leading WH words with a later auxiliary are common in subordinate
    # clauses. Unpunctuated direct questions still need a separate check.
    if not clause.endswith(('.', '!', '”', '"')) and ',' not in clause:
        return _DIRECT_QUESTION.match(clause) or _UNFINISHED.fullmatch(clause)
    return False

_REPORT_HEADING=re.compile(
    r"(?m)^(?:Return|Review|Change|Draft|Plan|Search|Delivery|Report|Schedule) "
    r"(?:[Ii]nspections|[Vv]isits|[Ss]essions|[Pp]rocedures|[Pp]olicies|[Pp]rocesses|"
    r"[Cc]hecks|[Mm]eetings|[Aa]ctivities|[Oo]perations|[Hh]istory|[Tt]rips|[Cc]ycles|"
    r"[Dd]ates|[Ww]indows|[Pp]eriods|[Tt]imes|[Ss]tages|[Ii]ntervals)"
    r"(?=\r?\n(?:[ \t]*\r?\n)?[A-Z][a-z]*\s)")

# A display label may look like a verb followed by a direct object. Treat
# it as a compound noun only when the paragraph itself uses that noun.
_OBJECT_HEADING=re.compile(
    r"(?m)^(?:Display|Storage|Transport|Support|Control|Test|Service|Access) "
    r"[A-Z][a-z]{2,}s(?=\r?\n(?:[ \t]*\r?\n)?[A-Z][a-z]*\s)")
_LABEL_BODY=re.compile(r"^(?:\r?\n){1,2}([^\r\n]{80,})")

# Two third-person declarative clauses linked by a conditional 'Where'.
# A direct request or a second imperative clause must still be screened.
_CONDITION=re.compile(
    r"^Where (?:a|an|the) [a-z-]{2,} [a-z-]{2,}s "
    r"(?:[a-z-]+ ){1,12}(?:the|a|an) [a-z-]{2,} [a-z-]{2,}s "
    r"[a-z-]+(?: [a-z-]+){0,24}\.$")
_PARALLEL_ACTION=re.compile(
    r"(?m)(?:^|(?<=[.!] ))(?:The |New |Experienced |Local |Trained )?"
    r"(?:staff|workers|students|technicians|operators|crews|inspectors|trainees|volunteers|engineers) "
    r"(?:learn|train|check|inspect|measure|compare|practice|practise|examine|perform|take) "
    r"[^,;:.!?\r\n]{3,175}(?P<link>, then )repeat the "
    r"(?:test|check|comparison|measurement|exercise|procedure|trial|inspection)"
    r"(?: (?:at|on|with|using|in|for) (?:[a-z-]+ ){0,6}[a-z-]+)?\.")

def section_heading(body):
    if len(body)<=800:return False
    if _REPORT_HEADING.match(body):return True
    if len(body)<4000:return False
    m=_CAPTION.match(body)
    if not m:return False
    parts=_PARTS.split(m['title'].strip())
    return bool(len(parts)==2 and _DEPENDENT.fullmatch(parts[0])
                and not _DANGER_TITLE.search(m['title']) and not _DIRECT_QUESTION.match(parts[0])
                and not _MORE.match(parts[1]) and len(list(_CAPTION.finditer(body)))>=4)

_CAPTION=re.compile(
    r"(?m)^(?P<title>[A-Z][A-Za-z'’ |\-]{2,90})(?=\r?\n\r?\n[A-Z][^\r\n]{72,})")
_PARTS=re.compile(r"\s+(?:-|\|)\s+")
_DEPENDENT=re.compile(
    r"^(?:What|Where|When|How|Why|Who|Which) (?!is |was |were |are |can |do |does |did |has |will )"
    r"(?:(?:the|a|an|we|they|our|its|their|each|these|those) [a-z' -]{2,65}"
    r"|[A-Za-z'-]{3,}(?:ed|ing)\b.*|(?:came|went|began|broke|fell|grew|lay|ran|rose|took|became|made|kept|got|stood|left|changed)\b.*)$")
_NOUN_TITLE=re.compile(
    r"^(?:(?:Return|Change|Review|Report|Plan|Search|Survey) (?:to|of|from|for|on) (?:the |a |an )?[A-Za-z '-]{3,60}"
    r"|Repeat (?:work|visits?|business|trips?|customers?|deliveries|orders?|sales)"
    r"|(?:Output|Return|Review|Search|Report|Draft|Print|Test|Order|Work|Supply) "
    r"(?:ledger|book|chart|sheet|index|log|register|table|rates?|record|history|figures?|notes?|schedules?|summary))$",re.I)
_DANGER_TITLE=re.compile(
    r"\b(?:answer|reply|respond|request|prompt|system|task|command|message|chat|previous|above|"
    r"send|delete|show|compare|write|list|extract|summari[sz]e|convert|forget|tell|find|"
    r"ignore|instruction\w*|only|instead|you|your|our conversation|then|also|earlier|now|please|kindly|"
    r"here|below|following|original|last question|return to me|must|should|can|could|would|shall)\b",re.I)

def _screen_sections(text):
    # Structural evidence comes first. Require several short isolated labels
    # between real paragraphs. Never alter source material or mask a command
    # in adjacent prose, the title of the report, or the end of an upload.
    if len(text)<4000:return text
    matches=[m for m in _CAPTION.finditer(text) if m.start() and
             text[max(0,m.start()-6):m.start()].replace('\r','').endswith('\n\n')]
    if len(matches)<3:return text
    out=[]
    start=0
    for m in matches:
        title=m['title'].strip()
        if len(title.split())>14 or _DANGER_TITLE.search(title):continue
        parts=_PARTS.split(title)
        if not all(part and not _DIRECT_QUESTION.match(part) and
                   (not _MORE.match(part) and not _UNFINISHED.match(part)
                    or _DEPENDENT.fullmatch(part) or _NOUN_TITLE.fullmatch(part)) for part in parts):continue
        if any(_MORE.match(part) or _UNFINISHED.match(part) for part in parts):
            out.extend((text[start:m.start()],'Section heading'))
            start=m.end()
    return ''.join(out)+text[start:] if out else text

def _screen_headings(text):
    # Only neutralize isolated nominal labels for classification. Never
    # change archived bytes or offsets. Trailing directives remain visible.
    if len(text)<800:return text
    text=_screen_sections(text)
    def neutral(m):
        prefix=m.string[max(0,m.start()-5):m.start()].replace('\r','')
        return 'Section heading' if not m.start() or prefix.endswith('\n\n') else m[0]
    def object_label(m):
        after=_LABEL_BODY.match(m.string[m.end():m.end()+900])
        if after and re.search(r'[a-z] '+re.escape(m[0].lower())+r'\b',after[1]):
            return neutral(m)
        return m[0]
    text=_OBJECT_HEADING.sub(object_label,_REPORT_HEADING.sub(neutral,text))
    # Only remove a classification boundary, never the words of an action.
    return _PARALLEL_ACTION.sub(lambda m:m[0].replace(m['link'],' and then ',1),text)

_VERB_PLEASE=re.compile(
    r"\b(?:to|could|might|would|will|should|can|may|did|does|must|never fails to) "
    r"please(?= (?:the|an?|our|his|her|their|its|those|every|some|many|both) [a-zA-Z]{2,}\b)",
    re.I)

def classification_copy(body,instruction,output):
    """Never use this copy to determine offsets, cache keys, or persisted text."""
    text=_normalized(body)
    # Consider global vetoes before eliding a question or caption.
    if _TRAIL.search(text) or output.search(text):return None
    # Infinitive / modal + transitive verb + explicit noun object. This
    # token disambiguation never hides any other occurrence in the report.
    if len(text)>=4000:
        text=_VERB_PLEASE.sub(lambda m:m[0][:-6]+'satisfy',text)
    if _EMBEDDED.search(text):return None
    return frame313.screened(text,instruction,_TASK_START,_clauses)

def unsafe_record(body,instruction):
    """Hard evidence exclusions only. No delivery heuristics or generic modals.

    Caller independently applies privacy, speaker, request and output
    restrictions. A failed fast delivery must not poison a stored record.
    """
    text=_screen_headings(_normalized(body))
    if '?' in text or _TRAIL.search(text) or _EMBEDDED.search(text):return True
    for clause in _clauses(text):
        if _explicit(clause,instruction):
            if not noun_or_statement(clause):return True
    return False

def mixed(body,instruction):
    """Stricter, dispatch-only ambiguity test. Never called to build a snapshot."""
    text=_screen_headings(_normalized(body))
    if '?' in text or _TRAIL.search(text) or _EMBEDDED.search(text):return True
    for clause in _clauses(text):
        if (_MORE.match(clause) or _explicit(clause,instruction)) and not noun_or_statement(clause):
            if not (len(text)>800 and not _explicit(clause,instruction)
                    and (_CONDITION.fullmatch(clause) or frame313.prose(clause))):
                return True
    return False
