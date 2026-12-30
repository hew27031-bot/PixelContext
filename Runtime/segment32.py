"""Message privacy gate."""
import re, unicodedata

_PRIVATE = re.compile(r'\bprivate\b', re.I)

_ORDINARY = re.compile(
    r'[ \t]+(?:gardens?|launch(?:es)?|boats?|yachts?|vessels?|docks?|piers?|'
    r'roads?|drives?|driveways?|paths?|lanes?|beaches?|courtyards?|parks?|'
    r'railways?|aircraft|jets?|planes?|cars?|vehicles?|buses|bus|trains?)\b'
    r"(?!['’]s?\b|[ \t]+(?:notes?|messages?|details?|information|data|records?|address(?:es)?|"
    r'contacts?|codes?|keys?|plans?|files?|coordinates?|locations?|numbers?|access)\b)', re.I)

_DIRECTIVE = re.compile(
    r"\b(?:confidential|incognito|redacted|off[ -]the[ -]record|"
    r"(?:do\s+not|don['’]?t|never|must\s+not|not\s+to)\s+(?:ever\s+)?"
    r"(?:share|disclose|reveal|publish|log|store|archive|retain|save|remember|record|keep)|"
    r"not\s+for\s+(?:sharing|storage|publication|distribution|memory)|"
    r"keep\s+(?:it|this|that)\s+(?:to\s+yourself|between\s+us)|"
    r"(?:keep|treat|mark)\s+(?:this|it|these|that)(?:\s+as)?\s+private)\b", re.I)

def private(text: str) -> bool:
    """Whole-message privacy gate, additional to automemory.allowed."""
    normalized = unicodedata.normalize('NFKC', text)
    if normalized != text:
        from automemory import allowed
        if not allowed(normalized):
            return True
    return bool(_DIRECTIVE.search(normalized) or any(
        not _ORDINARY.match(normalized, m.end()) for m in _PRIVATE.finditer(normalized)))
