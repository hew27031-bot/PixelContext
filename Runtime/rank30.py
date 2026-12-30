"""English query terms and their fixed groups."""
from structure30 import terms

STOP=set("""a an the my our by am it to was were is are this that those these do be been or which who why whose how when what where these in of out for at from i and have has as can could you we us will some had did get he she it him his her their them me its does being him on so my there not no been should would just with about name named choose tell only please find show original give return reply include make use all total exactly according happened list the any under if item mentioned under project record while both same following correct previous before after first final current latest last old new one two now""".split())

SYN={}

for words in ('cost budget cap price fee spending priced amount paid', 'owner lead responsible manager owns run custodian', 'delivery dispatch due deadline arrive arrival date', 'where location assigned store warehouse destination bay place', 'when time calendar date', 'chair seats seating', 'version revision release build', 'total sum combined altogether', 'number quantity count units', 'status state pending approved', 'replacement replace switch change transfer', 'color colour shade', 'catalog catalogue register ledger inventory', 'given called named known', 'buy bought purchase purchased', 'depart leaves leave departure', 'transport sent send ship shipment carried carry', 'assigned allocation responsible ownership', 'receive received arrival', 'find found finding', 'first initial original', 'final confirmed latest last'):
    group=set(words.split())
    for k in group:SYN.setdefault(k,set()).update(group-{k})

def stem(w):
    if not w.isalpha() or len(w)<5:return w
    if w.endswith('ies'):return w[:-3]+'y'
    if w.endswith(('ing','ed')) and len(w)>5:
        s=w[:-3] if w.endswith('ing') else w[:-2]
        if len(s)>3 and s[-1]==s[-2]:s=s[:-1]
        return s.rstrip('e')
    if w.endswith('s') and not w.endswith(('ss','us','is')):w=w[:-1]
    return w[:-1] if w.endswith('e') and len(w)>=5 else w

def tokens(text):
    a=terms(text)
    b=[]
    for w in a:
        if w not in STOP and (len(w)>1 or w.isnumeric()):b.append(w)
        if '-' in w and w.replace('-','').isalpha():b.extend(z for z in w.split('-') if len(z)>2 and z not in STOP)
    return b
