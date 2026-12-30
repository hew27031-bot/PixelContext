"""English entity name cues and stop words."""
import re

_SKIP=set('''what where which whom does were are was when why how who if would did name at with for the as according under from now who tell describe explain where is on by during give to can where in has do should could after return show'''.split())

_DROP=set('''currently original originally approved initial initially originally latest requested known previous presently notes team outset starting question project please named said shown use told described specific particular information reported report mention mentioned answer exact called detail next before became decided approved used again taken found'''.split())

def _names(q):
    found=[]
    for m in re.finditer(r"\b[A-Z][A-Za-z'’-]{1,35}(?: [A-Z][A-Za-z'’-]{1,35}){1,4}",q):
        terms=m[0].split()
        while terms and terms[0].lower() in _SKIP:terms.pop(0)
        if len(terms)>1:found.append(re.sub(r"['’]s$",'',' '.join(terms)))
    return found
