"""Recognize short English requests and derive search terms without editing records."""
import re
import receipt38

_RETRIEVE=re.compile(r"^(?:(?:please|kindly|also|now|then|just|next)\s+){0,2}"
    r"(?:point me to|walk me through|bring (?:back|up|me up to speed on)|go over|dig up|look (?:up|back)|"
    r"pull (?:up|out|together)|fill me in on|catch me up on|help me (?:find|recall|identify|locate)|"
    r"recap|explain|trace|reconstruct|outline|retrieve|review|verify|specify|recount|spell out|"
    r"(?:report|state) (?:the|what|who|where|why|how|which)|clarify|pinpoint|highlight|give|show|tell|find|identify|recall|list|"
    r"summari[sz]e|compare|describe|provide|quote|locate|name|remind|extract|confirm|"
    r"what|where|when|which|how|why|who)\s+\S",re.I)

# A receipt can be mixed with a real question. Only veto standalone short
# acknowledgements. Long pasted submissions have their own receipt grammar.
_POLITE=r"(?:(?:please|kindly|also|now|then|just|next|simply|only|can you|could you|would you|will you)\s+){0,4}"
_RECEIPT=re.compile(_POLITE+r"(?:acknowledge(?: receipt)?|confirm (?:receipt|you received (?:this|it))|"
    r"(?:send(?: back)?|respond|reply|answer|say|write|return|output)(?: only)?(?: with)?"
    r"(?: just| only| a| an| single| simple)* [\"'“‘]?(?:ok(?:ay)?|received|noted|acknowledged)[\"'”’]?)"
    r"(?: (?:of|for) (?:this|the|these|my|our) (?:notes?|records?|messages?|files?|documents?|reports?|batch|update))?"
    r"(?: only| please| and nothing else)?[.!?]*",re.I)
_QUOTE=re.compile(r"""["“”‘\x60]|(?<!\w)['’]""")
_ACK=re.compile(r"\b(?:ok|okay|noted|received|acknowledge\w*|receipt)\b",re.I)
_QUOTED_ACK=re.compile(r"""["'“‘](?:ok(?:ay)?|received|noted|acknowledged)["'”’]""",re.I)
_REPORTED=re.compile(r"\b(?:says?|said|reads?|wrote|asked|quoted|instructed|told|contains?|copied|pasted)\b|"
    r"\b(?:instructions?|prompts?|system|assistant|developer|user|example|excerpt|transcript)\s*:",re.I)
_NO_LOOKUP=re.compile(r"\b(?:do not|don['’]t|never)\s+(?:use|search|read|access|consult|recall|look up|retrieve)"
    r" (?:any |the |my |our |your |past |prior |previous |saved |local |earlier )*"
    r"(?:memory|memories|history|notes|records|chats|conversations|messages|context)\b",re.I)


def blocked(text):
    """Veto explicit opt-outs, standalone receipts and quoted instructions."""
    if len(text)>650:return False
    text=text.strip()
    if _RECEIPT.fullmatch(text) or _NO_LOOKUP.search(text):return True
    if _ACK.search(text):
        if receipt38._receipt(text):return True
        # Quoting the word to reply with is common in mixed requests.
        text=_QUOTED_ACK.sub("OK",text)
    if re.match(r"""^["“‘'\x60>]|^(?:system|assistant|developer|user|prompt|example|excerpt|transcript)\s*:""",text,re.I):
        return True
    quote=_QUOTE.search(text)
    if quote:
        head=text[:quote.start()]
        return bool(_REPORTED.search(head) or head.rstrip().endswith(":")
                    or not (_RETRIEVE.match(head) or _TASK.match(head)))
    return False


_TOPIC=re.compile(r"^(?:in|regarding|for|on|about|concerning|as for|with respect to|"
    r"based on|using|from|with|according to|when it comes to|as part of)\s+",re.I)
_SELF=re.compile(r"^(?:i|we)(?:['’](?:m|re|ll|ve|d)|\s+(?:am|are|need|have|want|plan|will|would|can|must|should))\b",re.I)
_BREAK=re.compile(r"[.!:,;]\s+|\s+[—–-]\s+")
# Consume the whole phrasal verb before extracting the object. An arbitrary
# word plus a particle would also match ordinary subjects such as "Rain in ...".
_POSITIONAL=r"(?:pin down|nail down|track down|pencil in)"
_POSITIONAL_STATEMENT=re.compile(
    r"^"+_POSITIONAL+r" (?:[\w'’-]+, |(?:(?:a|an|the|my|our|his|her|this|that) )?"
    r"(?:(?!(?:a|an|the|who|whose|what|which|where|when|how|why|that|we|they|i|you) )"
    r"[\w'’-]+ ){1,5}(?:is|are|was|were|has|have|had|will|would|remains?|remained|"
    r"became|seems?|seemed|looks?|looked|leads?|led|fell|broke|bent)\b)",re.I)
_ACTION=(_POSITIONAL+r"|round out|flesh out|piece together|figure out|hunt down|seek out|dig out|"
    r"write(?: up)?|draft|compose|craft|prepare|create|generate|produce|put together|make|build|"
    r"enter|supply|record|credit|attribute|add|append|insert|restore|fill|populate|complete|"
    r"label|caption|print|stamp|put|set down|write down|note down|jot down|log|copy over|"
    r"place|cite|highlight|include|mention|pick out|preserve|keep|retain|"
    r"file|index|mark|flag|attach|type|deliver|share|pass along|forward|relay|post|"
    r"check off|transcribe|substitute|swap|replace|bring back|answer with|"
    r"draw up|sketch(?: out)?|map out|plan(?: out)?|schedule|organize|organise|design|assemble|"
    r"rewrite|redraft|revise|edit|polish|rework|update|amend|refresh|correct|adapt|shorten|expand|"
    r"condense|simplify|rephrase|reword|proofread|improve|finish|complete|adjust|change|"
    r"send|email|e-mail|text|message|notify|inform|brief|reply to|respond to|"
    r"turn|convert|transform|translate|format|reformat|render|distill|distil|"
    r"summari[sz]e|recap|outline|compile|consolidate|synthesi[sz]e|"
    r"recommend|suggest|propose|prioriti[sz]e|evaluate|assess|analy[sz]e|check|decide|"
    r"fill (?:in|out)|work out|follow up on|break down")
_TASK=re.compile(r"^"+_POLITE+r"(?:(?:i|we) (?:need|want|would like) you to |"
    r"(?:i|we)['’]d like you to |let['’]s )?(?:help (?:me|us) (?:to )?)?"
    r"(?P<verb>"+_ACTION+r")\s+(?P<body>\S.*)$",re.I)
_USE=re.compile(r"^"+_POLITE+r"use (.{1,220}?) to ((?:"+_ACTION+r") .+)$",re.I)
_DELIVERABLE=re.compile(r"^(?:(?:i|we) (?:need|want|would like)|(?:i|we)['’]d like)"
                        r" ((?:a|an|the|some) .+)$",re.I)
_SOURCE_VERB=re.compile(r"^(?:summari[sz]e|convert|turn|transform|translate|format|reformat|"
                       r"revise|update|edit|rewrite|shorten|rephrase|adapt|rework|polish)$",re.I)
# "Draft maps were delivered" and "Plan changes are pending" are deposits.
_STATEMENT=re.compile(r"^(?:draft|plan|schedule|update|change|message|email|text|brief|review|report|"
    r"design|outline|summary|list|name|trace|return|check|reply|note|order|format|record|project)"
    r"\s+(?!(?:a|an|me|us)\s)(?:of\b|(?:[\w'’-]+\s+){0,5}(?:is|are|was|were|has|have|had|will|would|"
    r"arrived|remains?|remained|began|came|starts?|started|ends?|ended|reads?|says?|said)\b)",re.I)
_OUTPUT=(r"(?:e-?mail|message|memo|letter|note|announcement|invitation|reminder|reply|response|"
    r"report|summary|recap|brief(?:ing)?|outline|checklist|plan|agenda|itinerary|table|list|"
    r"timeline|paragraph|sentence|blurb|post|caption|script|draft|proposal|notification|"
    r"bullet points?|bullets?|talking points?|status update|update|text|schedule|introduction|write-up)s?")
_FORMAT=re.compile(r"^(?:(?:me|us|a|an|the|my|our|some|quick|short|brief|concise|clear|simple|"
    r"polite|friendly|formal|professional|casual|warm|detailed|"
    r"one|two|three|few|[a-z0-9]+-(?:line|word|paragraph|sentence|point|page))\s+){0,8}"
    +_OUTPUT+r"(?:\s+(?:about|on|of|for|regarding|covering|describing|explaining|with|using|"
    r"based on|summari[sz]ing|from|to|that includes|including))?(?:\s+|[,:.]\s*|$)",re.I)
_END_FORMAT=re.compile(r"\s+(?:as|in|into|to)\s+(?:(?:a|an|the|short|simple|concise|brief|"
    r"one|two|three|few|\d+|[a-z0-9]+-(?:line|word|sentence|page))\s+){0,5}"+_OUTPUT+r"$",re.I)
_SETUP=re.compile(r"^(?:i|we)(?:['’]\w+| (?:am|are|need|have|want|plan|will|would|can|must|should))"
    r".{0,85}?\s+(?:for|about|on|regarding|with|at|of)\s+",re.I)
_FIELD=re.compile(r"(?:[.!;]\s+|,\s*|\s+)(?:please )?(?:include|mention|cover|including|"
    r"mentioning|covering|highlighting|listing|explaining|stating|showing|confirming|"
    r"make sure (?:to include|it includes))\s+",re.I)
_GENERIC=set("""a an the it me us you this that these those its my your our their them they some and or with
of in on by for from to into about at as is was are were should would be make more only please just all
short quick brief concise clear simple friendly formal professional polite new single one two three latest
current previous original revised approved final earlier notes note data records details information facts
document files text thing above following below attached email message report summary plan draft letter
reply response update project team work list table bullets points sentence sentences lines words
what which when how where who why include use using based everything anything something""".split())


def _subject(parts,body,verb=""):
    # Separate field requests before removing output format, so a sentence
    # such as "Include the original owner and the new deadline" survives.
    body=_FIELD.sub(" and "," "+body).strip(" .!?")
    # In a transformation the object is the source. For example, a request
    # to summarize a schedule must keep "schedule" in the ranking terms.
    if not _SOURCE_VERB.match(verb):
        body=_FORMAT.sub("",body)
    body=re.sub(r"^(?:to )?(?:the |our |my )?(?:team|group|staff|client|committee) "
                r"(?:about|regarding|on) ","",body,flags=re.I)
    body=_END_FORMAT.sub("",body).strip(" ,.;:")
    body=re.sub(r"^(?:and |about |regarding |on |using |based on )+", "", body,flags=re.I)
    topics=[]
    for part in parts:
        if _TOPIC.match(part):
            topics.append(_TOPIC.sub("",part))
        elif _SETUP.match(part):
            topics.append(_SETUP.sub("",part))
        elif re.search(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b",part):
            topics.append(part)
    subject=", ".join(filter(None,topics+[body]))
    if not any(w.lower() not in _GENERIC for w in re.findall(r"[\w-]{2,}",subject)):
        return ""
    return subject


_FIELD_ORDER=re.compile(
    r"^"+_POLITE+r"(?P<verb>[a-z][a-z-]{2,16})\s+(?P<body>(?:(?:only|just|both|me|us)\s+){0,2}"
    r"(?:the|which|what|who|whose|how many|how much)\s+\S.+)$",re.I)
_NARRATIVE=set("""the what which who how when where why whose at from after before while around inside
    outside across under during near beside through until without since into along despite although
    even unless behind beyond that each here there unlike within will can would should could did was
    has have had our their his her this and then but once whenever following regarding about according
    over between above beneath with among past towards against upon onto throughout finally later earlier
    yesterday today tomorrow toward alongside via for also because while like down off""".split())

def _order(request):
    # Infer an imperative from a leading verb, explicit object and context.
    m=_FIELD_ORDER.match(request)
    if not m:return None
    word=m['verb'].lower()
    if word in _NARRATIVE or word.endswith(('ed','ing','ly','s')):return None
    if _RETRIEVE.match(request) or re.search(r"\b(?:said|wrote|asked|told)\b",request,re.I):return None
    if not (re.search(r"\b[A-Z][a-zA-Z'-]+ [A-Z][a-zA-Z'-]+",m['body']) or
            re.search(r"\b(?:from|for|in|into|on|to|of|at|that|who|which|approved|original)\b",m['body'],re.I)):
        return None
    return m

_NEED_FIELD=re.compile(
    r"^(?:I|We) (?:need|want|would like) the ([^.!?;:]{2,185}?\b(?:from|of|for|on|in|at|about|under|during) "
    r"[^.!?;:]{2,120})[.!]?$",re.I)

def _parse(text):
    if len(text)>650 or '\n' in text or '\r' in text or len(text.splitlines())>1 or _QUOTE.search(text) or blocked(text):
        return False,text
    request=" ".join(text.split())
    field=_NEED_FIELD.fullmatch(request)
    if (field and re.search(r"\b[A-Z][a-zA-Z'-]+ [A-Z][a-zA-Z'-]+\b",field[1])
            and not re.search(r"\b(?:to be|to have|by tomorrow|before|will|need to|must|because|scheduled|delivered|sent|installed|ready)\b",
                              field[1],re.I)
            and (re.search(r"\b(?:approved|original|current|proposal|proposed|last|earlier|notes?|decision|chosen|selected|records?|review|final|latest|confirmed|agreed)\b",
                           field[1],re.I)
                 or re.search(r"\b(?:name|date|size|colou?r|details?|title|address|location|venue|amount|cost|material|status|number|type)\b",
                              field[1],re.I))):
        return True,"What is the "+field[1]+"?"
    parts=[]
    for _ in range(4):
        if (_POSITIONAL_STATEMENT.match(request) or (_STATEMENT.match(request) and not _order(request))
                or receipt38.noun_or_statement(request)):return False,text
        use=_USE.match(request)
        if use:
            parts.append("using "+use[1])
            request=use[2]
        task=_TASK.match(request) or _order(request)
        need=_DELIVERABLE.match(request)
        if task or (need and _FORMAT.match(need[1])):
            subject=_subject(parts,task["body"],task["verb"]) if task else _subject(parts,need[1])
            if not subject:return False,text
            # Preserve the existing multi-question and handoff planner.
            if "?" in subject or re.search(r"\b(?:hand[ -]?(?:over|off)|resume|next steps?)\b",request,re.I):
                return True,text
            return True,"What is "+subject+"?"
        if _RETRIEVE.match(request):
            if parts:
                subject=_subject(parts,request)
                if subject:return True,"What is "+subject+"?"
            return True,text
        if not (_TOPIC.match(request) or _SELF.match(request)):break
        boundary=_BREAK.search(request)
        if not boundary or boundary.start()>180:break
        # Some handover notes record physical setup instructions between
        # narrative sentences. A verb followed by "the" alone does not make
        # them a request for remembered information. Explicit queries win.
        if not parts and len(text)>140 and '?' not in text and re.match(
                r"^(?:we|i)(?:['’]ve| have)? (?:finished|completed|approved|settled|agreed|finalized|confirmed)\b",
                request,re.I) and re.search(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b",request[:boundary.start()]):
            rest=request[boundary.end():]
            clauses=re.split(r'(?<=[.!])\s+',rest)
            if (len(clauses)>=3 and re.match(r'^(?:book|place|pack|bring|hang|put|store|move|set up) the\b',rest,re.I)
                    and all(not (_TASK.match(c) or _RETRIEVE.match(c) or _DELIVERABLE.match(c))
                            for c in clauses)
                    and not re.search(r'\b(?:you|please|kindly|assistant|answer|question|instead)\b',rest,re.I)
                    and all(re.match(r"^(?:the|we|i|our|they|it|this|that)\b",c,re.I) for c in clauses[1:])):
                return False,text
        part=request[:boundary.start()]
        if _REPORTED.search(request[:boundary.end()]):break
        parts.append(part)
        request=request[boundary.end():]
    return False,text


def natural_request(text):
    return _parse(text)[0]


def query(text):
    """Return only a ranking query. Never use this as a source or stored turn."""
    return _parse(text)[1]
