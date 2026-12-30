"""Conservative checks over the supplied English excerpts only.

A missing result means there is no candidate in this evidence. It says
nothing about the full archive. Never fill a gap or modify a source here.
"""
import re

import rank30
import scoped34
import sense35


def _words(pattern):
    return re.compile(r"\b(?:" + pattern + r")\b", re.I)


_MULTIPLE = _words(r"and|or|both|plus|also|together|combined|difference|compare|versus|"
                   r"respectively|as well as|each of|along with|more than|fewer than|"
                   r"explain|trace|summari[sz]e|timeline|history|why")
_OPEN = _words(r"unknown|undetermined|unavailable|unclear|unspecified|unrecorded|unconfirmed|"
               r"unannounced|tba|tbd|not (?:yet )?(?:known|recorded|set|specified|announced|"
               r"available|given|decided|disclosed|determined|listed)|to be (?:announced|"
               r"confirmed|determined|decided|set)|no (?:fixed|set|exact|specific|recorded)")
_COUNT = _words(r"how many|(?:number|count|quantity) of")
_TIME = _words(r"(?:what|which) (?:exact |local |clock )?(?:time|hour)|time of day|"
               r"(?:start|starting|departure|arrival|opening|closing|launch|finish) time")
_MONEY = _words(r"price|cost|fee|fare|budget|deposit|salary|tuition|rent|toll|charge|"
                r"funding|monetary value|total value|refund|payment|fine|pay|paid|spend|spent")
_MEASURE = _words(r"how (?:much|far|long|heavy|tall|wide|high|deep|fast|large|hot|cold|big)|"
                  r"weight|temperature|humidity|elevation|altitude|distance|length|amount|"
                  r"volume|speed|width|depth|height|capacity|rate|percentage|diameter|"
                  r"frequency|duration|thickness|dimensions|mass|pressure|size")
_REQUEST = _words(r"what|which|how|give|tell|find|state|list|specify|report|show|provide|recall")
_QUANTITY = _words(r"zero|nought|nil|none|one|two|three|four|five|six|seven|eight|nine|ten|"
                   r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
                   r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundreds?|thousands?|"
                   r"millions?|billions?|single|double|triple|twice|both|couple|pairs?|dozens?|"
                   r"half|quarter|third|score|gross|handful|several|few|many|multiple|"
                   r"unlimited|countless|numerous|plenty|no more|neither|nobody|nothing")
_CLOCK = _words(r"\d{1,2}[:.]\d{2}(?:\s*[ap]\.?m)?|\d{1,2}\s*(?:[ap]\.?m|hours?|o['’]?clock)|"
                r"\d{3,4}\s*(?:h|hours?|utc|gmt)|dawn|daybreak|sunrise|noon|midday|midnight|"
                r"sunset|dusk|twilight|morning|evening|afternoon|nightfall|o['’]?clock|"
                r"breakfast|lunchtime|lunch|supper|dark|half past|quarter (?:to|past)")
_DATE = _words(r"(?:19|20)\d{2}[-/]\d\d?[-/]\d\d?|(?:in|since|during|of|from|until) (?:19|20)\d{2}|\d+(?:st|nd|rd|th)|"
               r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?) \d{1,2}")
_LABEL = _words(r"(?:room|project|route|platform|gate|section|page|chapter|version|"
                r"phase|batch|model|lot|table|unit|id|code)\s*#?\d+")
_MONEY_VALUE = _words(r"free|complimentary|waived|nothing|no charge|no fee|gratis|"
                      r"pro bono|on the house|donation|pay what you (?:can|want)|"
                      r"dollars?|euros?|pounds?|cents?|pence|quid|bucks?|usd|gbp|eur")
_INDIRECT = _words(r"as (?:much|many|long|wide|high|far|tall|heavy) as|same as|"
                   r"unchanged|per (?:person|group|team)|each|apiece|all|every|"
                   r"no|only|without|empty|full|entire|equal|roughly|approximately|sole|solo|alone|"
                   r"standard|normal|usual|average|above|below|before|after|past|sunup|first light|twice|"
                   r"large|tiny|small|short|huge|light|heavy|high|low|tall|wide|narrow|"
                   r"hot|cold|warm|boiling|freezing|long|deep|shallow|room temperature|"
                   r"until|later|earlier|about|nearly|varies|depends|variable")
_APPROVE = _words(r"approv(?:e[ds]?|al)|authori[sz]e[ds]?|adopt(?:ed)?|ratif(?:y|ied)|"
                  r"settle[d]? on|chose[n]?|choose|confirmed|finali[sz]ed|signed off|"
                  r"finally (?:decide[d]?|select(?:ed)?)|vote[d]?")
_PROPOSE = _words(r"propos\w*|suggest\w*|pending|consider\w*|recommend\w*|"
                  r"put forward|offered|requested|postpon\w*|awaiting|before deciding")
_UNRESOLVED = _words(r"withheld approval|yet to decide|before deciding|no decision|"
                     r"(?:still |left |remains? )?pending|not yet approved|"
                     r"awaiting (?:a |the )?(?:vote|approval|decision)|took no action|"
                     r"only (?:a )?(?:proposal|suggestion)|proposal only|under consideration")
_DECIDED = _words(r"accepted|adopted|agreed|settled|selected|picked|decided|went with|"
                  r"green[ -]?lit|go[ -]?ahead|cleared|ratified|kept|retained|"
                  r"replaced|switched|remains|stands|unchanged|in (?:force|effect)|"
                  r"effective|will use|now|ultimately|finally|signed|implemented|"
                  r"rejected|denied|declined|refused|cancell?ed|withdrawn|vetoed")
_DIMENSIONS = {
    "duration": r"seconds?|minutes?|hours?|days?|weeks?|months?|years?|duration|how long",
    "length": r"(?:milli|centi|kilo)?met(?:er|re)s?|inches|feet|foot|miles?|yards?|"
              r"width|height|distance|depth|elevation|diameter|length|wide|far|long|deep|tall|cm|mm|km",
    "mass": r"weight|weigh\w*|heavy|(?:kilo)?grams?|tons?|tonnes?|kg|lbs?|ounces?",
    "volume": r"volume|(?:milli)?lit(?:er|re)s?|gallons?|pints?|ml",
    "temperature": r"temperature|degrees?|celsius|fahrenheit|hot|cold",
    "frequency": r"frequency|(?:kilo|mega|giga)?hertz|(?:k|m|g)?hz",
    "fraction": r"humidity|percent(?:age)?|per cent",
}
_UNITS = {kind: _words(units) for kind, units in _DIMENSIONS.items()}
_NUMBER = r"(?:\d+(?:[.,]\d+)*|" + _QUANTITY.pattern + r")"
_TYPED = {kind: re.compile(r"(?<!\w)" + _NUMBER + r"[\s-]*(?:" + units + r")\b", re.I)
          for kind, units in _DIMENSIONS.items()}
_PRICE = re.compile(r"[$£€¥]\s*\d[\d,.]*|" + _NUMBER + r"\s*(?:dollars?|euros?|cents?|pence|usd|eur|gbp)\b", re.I)
_UNCERTAIN = "The excerpts may not establish the requested field. Check the original wording."

# A matching subject can dominate the word overlap even though the one
# relation the reader asked about is absent. These checks only add warnings.
_ROLE = _words(r"(?:who (?:is|was)|name of|name|identify|which|find|give|tell|show|provide)"
               r"(?: (?:me|us|the|its|our|their|['’]s|original|new|current|lead|chief|head|"
               r"audio|sound|recording|mixing|executive|creative|art)){0,4} "
               r"(host|presenter|engineer|director|producer|editor|"
               r"designer|artist|illustrator|author|writer|composer|photographer|narrator|"
               r"manager|supervisor|coordinator|organizer|organiser|founder|owner|operator|curator)")
_WHO_ACTION = _words(r"who (?:(?:has|had|will|actually|originally|finally|first) ){0,3}"
                     r"(?!(?:is|was|are|were|did|does|do|can|should|would|could|the|a|an)\b)([a-z]+)")
_STREET = _words(r"(?:which|what|give|find|provide|name)(?: (?:is|was|the|exact|me|of)){0,4} "
                 r"(?:street(?: name| address)?|road|avenue)(?= (?:do|does|did|is|was|will|of|for|on|in|from)\b|[?.]|$)")
_ROAD_NAME = _words(r"street|road|avenue|boulevard|lane|terrace|highway|parkway|crescent|alley|"
                    r"(?-i:[A-Z0-9]\S*) (?:drive|way|court|square|place|plaza|st|rd|ave|blvd|ln|dr|ct|hwy|pkwy)")
_PRINT_LOCATION = _words(r"where|(?:which|what) (?:city|town|country|location|site)")
_PRINT = _words(r"print(?:s|ed|ing)?")
_PLACE = _words(r"(?:in|at|near|outside|inside) (?:the |our )?(?-i:[A-Z]\w+)|"
                r"on[ -]site|in[ -]house|locally|overseas|abroad")


def _field_warning(q, raw, lines):
    q = " ".join(q.split())
    if _STREET.search(q) and not _ROAD_NAME.search(raw):
        return "Check the street name. A nearby landmark alone may not identify it."
    if _PRINT_LOCATION.search(q) and _PRINT.search(q):
        if not any(_PRINT.search(line) and _PLACE.search(line) for line in lines):
            return "Check the printing location. Publication details alone may not establish it."
    role, action = _ROLE.search(q), _WHO_ACTION.search(q)
    if role or action:
        # A credit can be expressed by the role or its corresponding verb.
        terms = {m[1].lower() for m in (role, action) if m}
        if terms & {"host", "presenter", "hosted", "presented"}:
            terms.update(("host", "presenter", "present"))
        roots = {rank30.stem(w) for w in rank30.tokens(raw)}
        if not any(rank30.stem(w) in roots or sense35.links(w, raw)[1] for w in terms):
            return "Check the requested role. Other names in the excerpts may have different roles."
    return ""


def _scope(prompt, refs):
    """Exclude explicit sibling names, never infer a name from an absent heading."""
    names = list(dict.fromkeys(scoped34._names(prompt)))
    if len(names) != 1:
        return prompt, [r["text"] for r in refs], False
    name = names[0]
    literal = re.compile(r"(?<![\w-])" + r"\s+".join(map(re.escape, name.split())) + r"(?![\w-])", re.I)
    # A shared first or last token is insufficient. Require an explicit
    # alternative title of equal length, differing in just one position.
    words = name.split()
    other = []
    for i in range(len(words)):
        alt = [re.escape(w) for w in words]
        alt[i] = r"(?!(?:At|The|In|On|For|From|We|To|By|Our|As|With|Of)\b)[A-Z][A-Za-z'’-]+"
        other.append(r"\s+".join(alt))
    sibling = re.compile(r"(?<![\w-])(?:" + "|".join(other) + r")(?![\w-])")
    lines = []
    conflict = False
    current = None
    foreign = False
    for ref in sorted(refs, key=lambda r: (r["mid"], r["start"])):
        if ref["mid"] != current:
            current = ref["mid"]
            foreign = False
        for section in re.split(r"[;\n]|(?<=\.)\s+(?=[A-Z])", ref["text"]):
            section = section.strip()
            if not section:
                continue
            if literal.search(section) or section.startswith(("#", "---")):
                foreign = False
            if not literal.search(section) and sibling.search(section):
                conflict = True
                foreign = True
            if not foreign:
                clean = literal.sub(" ", section).strip("# []:.")
                if clean:
                    lines.append(clean)
    return literal.sub(" ", prompt), lines, conflict


def _kind(q):
    if not _REQUEST.search(q) or re.search(r"\b(?:who|when|where|whose|whether)\b", q, re.I):
        return None
    if re.search(r"\bhow many\b", q, re.I):
        return "count"
    if _TIME.search(q) and not re.search(r"\btime (?:of year|period|zone|frame)\b", q, re.I):
        return "clock time"
    if re.search(r"\bhow much\b", q, re.I):
        return "amount" if _MONEY.search(q) else "measurement"
    if re.search(r"\bhow (?:far|long|heavy|tall|wide|high|deep|fast|large|hot|cold|big)\b", q, re.I):
        return "measurement"
    # Only type the noun being requested. A frequency or budget can
    # also be incidental ("which person approved the budget?").
    head = re.search(r"\b(?:what|which|give|tell|find|state|list|specify|report|show|provide|recall)"
                     r"(?:['’]s| is| was| were| are)?\s+([^,?]{1,92})", q, re.I)
    if not head:
        return None
    field = re.split(r"\b(?:do|did|does|in|on|to|is|was|at|for|of|with|who|from|has|will|can|could|should|"
                     r"approv\w*|chang\w*|replac\w*|won|set)\b", head[1], 1, flags=re.I)[0]
    if re.search(r"\b(?:brand|type|kind|name|format|purpose|reason|source|mode|method|color|colour|material)\b", field, re.I):
        return None
    if _COUNT.search(head[1]) and re.search(r"\b(?:number|quantity|count)\b", field, re.I):
        return "count"
    if re.search(r"\b(?:number|identifier)\s*$", field, re.I):
        return "identifier"
    if _MONEY.search(field):
        return "amount"
    if _MEASURE.search(field):
        return "measurement"


def _value(kind, q, raw):
    # Ignore unrelated identifiers, calendar dates and clock readings,
    # but keep bare numbers, word numbers, and qualitative magnitudes.
    if kind == "identifier":
        if re.search(r"\d|\b[A-Z]{1,6}\b", raw) or _QUANTITY.search(raw):
            return "ok", ""
        if re.search(r"\b(?:number|code|identifier)\b", raw, re.I):
            return "weak", "Check the wording of the identifier."
    text = _LABEL.sub(" ", _DATE.sub(" ", raw))
    if kind == "clock time":
        text = re.sub(r"\b(?:19|20)\d{2}\b", " ", text)
        if _CLOCK.search(raw):
            return "ok", ""
    elif not _UNITS["duration"].search(q):
        # A decimal measure such as 3.75 kg is not a clock reading.
        text = _CLOCK.sub(lambda m: m[0] if re.fullmatch(r"\d+\.\d+", m[0]) else " ", text)
    if kind == "amount" and (_MONEY_VALUE.search(raw) or re.search(r"[$£€¥]", raw)):
        return "ok", ""
    # A value with an explicit incompatible unit cannot fill this slot.
    # Keep unlabelled numbers or ambiguous units for the reader.
    if kind != "amount" and not _MONEY.search(q):
        text = _PRICE.sub(" ", text)
    wanted = {unit for unit, pattern in _UNITS.items() if pattern.search(q)}
    if wanted or kind != "measurement":
        for unit, pattern in _TYPED.items():
            if unit not in wanted:
                text = pattern.sub(" ", text)
    if re.search(r"\d", text) or _QUANTITY.search(text):
        if kind == "clock time":
            return "weak", "Verify the time. A number alone may refer to a different field."
        return "ok", ""
    if kind == "count" and re.search(r"\b\w+,?\s+(?:and|plus)\s+\w+\b|(?:\w+,\s*){2}", text, re.I):
        return "weak", "Check whether an enumeration supplies the count."
    if (_OPEN.search(raw) or _INDIRECT.search(text) or
            (kind == "count" and re.search(r"\b(?:a|an) (?:single |sole )?\w+\s*(?:[.,;]|$)", text, re.I))):
        return "weak", "Check for an indirect or unspecified " + kind + "."
    return "missing", "No candidate " + kind + " in the supplied excerpts."


def review(prompt, refs):
    """Return (state, reason). 'weak' preserves every reference."""
    if not refs:
        return "missing", "No excerpts to check."
    if (_MULTIPLE.search(prompt) or prompt.count("?") > 1 or
            len(set(scoped34._names(prompt))) > 1):
        return "ok", ""
    q, lines, conflict = _scope(prompt, refs)
    raw = " ".join(lines)
    # A relative clause in "the name of the artist who painted ..." is
    # part of one request, including after task normalization.
    if len(re.findall(r"\b(?:what|which|whom?|when|where|how)\b", prompt, re.I)) > 1:
        if re.search(r"\bname of\b[^?.,]{1,70}\bwho\b", q, re.I):
            warning = _field_warning(q, raw, lines)
            if warning:
                return "weak", warning
        return "ok", ""
    if conflict and not raw.strip():
        return "missing", "Only a similarly named subject was found."
    if _OPEN.search(raw):
        return "weak", "The source may explicitly leave this field open."
    # A question about the status of a proposal can be answered by a
    # pending or negative record. Only guard requests for an approved value.
    direct = bool(re.search(r"\b(?:what|which|how|give|tell|name|state|list)\b", q, re.I))
    if (direct and _APPROVE.search(q) and not _PROPOSE.search(q) and
            not re.search(r"\b(?:whether|status|decision|yet|if|hop\w*|want\w*|expect\w*|plan\w*)\b", q, re.I)):
        remaining, pending = _UNRESOLVED.subn(" ", raw)
        if pending or _PROPOSE.search(raw):
            if not (_APPROVE.search(remaining) or _DECIDED.search(remaining)):
                if pending or (len(lines) == 1 and not re.search(r"[.!;]\s+\w", raw)):
                    return "missing", "A proposal alone does not establish an approved value."
                return "weak", "Verify the decision. The excerpts mention a proposal."
    kind = _kind(q)
    if kind:
        return _value(kind, q, raw)
    if conflict:
        return "weak", "Check which subject each excerpt describes."
    warning = _field_warning(q, raw, lines)
    if warning:
        return "weak", warning
    if _APPROVE.search(q) and (_APPROVE.search(raw) or _DECIDED.search(raw)):
        return "ok", ""
    detail = set(rank30.tokens(q)) - scoped34._DROP
    roots = {rank30.stem(w) for w in rank30.tokens(raw)}
    missing = {w for w in detail if rank30.stem(w) not in roots and not
               any(rank30.stem(v) in roots for v in rank30.SYN.get(w, ()))}
    if missing and len(missing) * 2 >= len(detail):
        linked = sense35.links(q, raw)[1]
        if any(rank30.stem(w) not in linked for w in missing):
            return "weak", _UNCERTAIN
    return "ok", ""

