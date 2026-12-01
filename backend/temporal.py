"""Source-preserving English clock candidates; no clinical inference."""
import re

SMALL = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
NUMBERS = {w:i for i,w in enumerate(SMALL)}
for tens,n in [('twenty',20),('thirty',30),('forty',40),('fifty',50)]:
    NUMBERS[tens]=n
    for i in range(1,10):NUMBERS[tens+' '+SMALL[i]]=n+i
NUM = r'(?:\d{1,4}|'+ '|'.join(re.escape(k).replace(r'\ ',r'[ -]+') for k in sorted(NUMBERS,key=len,reverse=True))+r')'
HOUR = r'(?:\d{1,2}|'+ '|'.join(SMALL[1:13])+r')'
SUFFIX = r'(?:[ap]\s*\.?\s*m\.?|(?:in\s+the\s+|this\s+)?(?:morning|afternoon|evening)|at\s+night)'
# Ordered broad patterns consume the ENTIRE ambiguous/invalid expression, so
# e.g. "10 or 5 a.m." cannot fall through to a false "5 a.m." candidate.
PATTERNS = [
 ('ambiguous',rf'{HOUR}\s+(?:or|versus)\s+{HOUR}(?:\s*{SUFFIX})?'),
 ('relative',rf'(?:half|quarter)\s+(?:past|to)\s+{HOUR}(?:\s*{SUFFIX})?'),
 ('special',r'(?:noon|midnight)'),
 ('clock',rf'{NUM}(?:(?:\s*[:.]\s*|\s+){NUM})?\s*{SUFFIX}'),
 ('clock24',r'\d{1,2}\s*:\s*\d{1,2}(?:\s*(?:hours?|hrs?))?'),
 ('oclock',rf'{HOUR}\s+o[’\x27]?clock(?:\s*{SUFFIX})?'),
 # Unsuffixed spoken times require a time-introducing preposition.
 ('unspecified',rf'(?:(?<=at\s)|(?<=by\s)|(?<=around\s)|(?<=about\s)){HOUR}(?:\s+{NUM})?'),
 ('duration',rf'{NUM}\s*(?:seconds?|minutes?|hours?)'),
]
# Duration recognition precedes unsuffixed clocks (e.g. 'at 10 minutes').
PATTERNS[-2], PATTERNS[-1] = PATTERNS[-1], PATTERNS[-2]
COMPILED=[(kind,re.compile(r'(?<![\w.:/])'+pattern+r'(?!\w)',re.I)) for kind,pattern in PATTERNS]
SUFFIX_RE=re.compile(SUFFIX+r'\s*$',re.I)

def number(word):
    w=re.sub(r'[ -]+',' ',word.strip().lower())
    return int(w) if w.isdigit() else NUMBERS.get(w)

def interpret(kind,raw):
    s=raw.lower().strip()
    if kind=='ambiguous':return '', 'ambiguous'
    if kind=='duration':return '', 'duration'
    if kind=='special':return ('12:00' if s=='noon' else '00:00'),'explicit'
    suffix=SUFFIX_RE.search(s);period=None
    if suffix:
        part=suffix.group().replace('.','').replace(' ','')
        period='am' if part.startswith('am') or 'morning' in part else 'pm'
        if 'night' in part:period='night'
        s=s[:suffix.start()].strip()
    subtract=0
    if kind=='relative':
        m=re.fullmatch(r'(half|quarter)\s+(past|to)\s+(.+)',s)
        hour=number(m[3]);minute=30 if m[1]=='half' else 15
        if m[2]=='to':subtract=minute;minute=0
    else:
        s=re.sub(r'\s*(?:hours?|hrs?)$','',s)
        s=re.sub(r'\s+o[’\x27]?clock$','',s)
        if re.fullmatch(r'\d{3,4}',s):hour=int(s[:-2]);minute=int(s[-2:])
        elif re.fullmatch(r'\d{1,2}\s*[:.]\s*\d{1,2}',s):hour,minute=map(int,re.split(r'\s*[:.]\s*',s))
        else:
            # Prefer an hour token followed by a complete minute phrase.
            m=re.fullmatch(r'('+HOUR+r')(?:\s+(.+))?',s)
            if not m:return '', 'invalid'
            hour=number(m[1]);minute=number(m[2]) if m[2] else 0
    if hour is None or minute is None or not 0<=minute<=59:return '', 'invalid'
    if period:
        if not 1<=hour<=12:return '', 'invalid'
        if period=='night':return '', 'ambiguous'
        hour=hour%12+(12 if period=='pm' else 0)
    elif kind=='clock24':
        if not 0<=hour<=23:return '', 'invalid'
    else:
        return '', 'ambiguous' if 1<=hour<=12 else 'invalid'
    total=(hour*60+minute-subtract)%(24*60)
    return f'{total//60:02d}:{total%60:02d}','explicit'

def scan_times(text):
    found=[]
    for kind,pattern in COMPILED:
        for match in pattern.finditer(text):
            a,b=match.span()
            if any(a<e and b>s for s,e,_,_ in found):continue
            found.append((a,b,kind,match.group()))
    result=[]
    for i,(a,b,kind,raw) in enumerate(sorted(found)):
        value,status=interpret(kind,raw)
        # Approximation markers are temporal uncertainty, not invented precision.
        lead=text[max(0,a-25):a]
        if status=='explicit' and re.search(r'\b(?:maybe|approximately|around|about|possibly)\s*(?:at\s*)?$',lead,re.I):status='uncertain'
        result.append({'id':i,'start':a,'end':b,'source':raw,'value':value,'status':status,'kind':kind})
    return result

def clock_values(text):
    return {c['value'] for c in scan_times(text) if c['value'] and c['status'] in ('explicit','uncertain')}

def units(text):
    candidates=scan_times(text)
    cuts={0,len(text)}
    for m in re.finditer(r'[.!?;]\s+|\n+',text):
        a=m.start()
        containing=next((c for c in candidates if c['start']<=a<c['end']),None)
        if containing:
            # A final AM/PM dot can end a sentence; internal dots cannot.
            if a!=containing['end']-1 or not re.match(r'[A-Z0-9]',text[m.end():]):continue
        elif text[a]=='.' and a>0 and text[a-1].isdigit() and text[a+1:a+2].isdigit():continue
        cuts.add(m.end())
    # Expose separate time-bearing clauses inside the same sentence.
    for m in re.finditer(r',\s+(?=(?:at\b|by\b|(?:and\s+)?(?:her|his|the|this)\b))|\s+(?=(?:and\s+)?(?:this\s+observation|the\s+assessment|at\s+\d)\b)',text,re.I):
        if any(c['start']<=m.start()<c['end'] for c in candidates):continue
        # Only split here when clocks occur both before and after the boundary
        # within the surrounding sentence; ordinary comma lists stay together.
        left=max(x for x in cuts if x<=m.start())
        right=min(x for x in cuts if x>m.start())
        if any(left<=c['start']<m.start() for c in candidates if c['kind']!='duration') and any(m.end()<=c['start']<right for c in candidates if c['kind']!='duration'):cuts.add(m.end())
    spans=list(zip(sorted(cuts),sorted(cuts)[1:]))
    return [{'id':i,'start':a,'end':b,'text':text[a:b]} for i,(a,b) in enumerate(spans) if a<b]
