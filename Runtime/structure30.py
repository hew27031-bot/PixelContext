"""English lexical tokenization."""
import re, unicodedata

_TRANSLATE = str.maketrans({**{c: "-" for c in "‐‑‒–—−"}, "’": "'", "‘": "'"})

_TOKEN = re.compile(r"[^\W_]+(?:[-_/.:'][^\W_]+)*")

def _fold(text):
    return unicodedata.normalize("NFKC",text).translate(_TRANSLATE).casefold()

def terms(text: str) -> list[str]:
    """Keep lexical order and repetitions. A code like 03-CA is a single term."""
    return [t.removesuffix("'s") for t in _TOKEN.findall(_fold(text))]
