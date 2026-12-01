"""Continuous time blocks: untimed text inherits the preceding observation time.
No LLM assignment gate and no per-sentence failure fallback.
"""
import re
import time
import local_llm as llm
from temporal import scan_times


def sentence_start(text, position, candidates):
    start=0
    for m in re.finditer(r'[.!?;]\s+',text[:position]):
        if any(c['start']<=m.start()<c['end'] for c in candidates):continue
        start=m.end()
    # ASR may omit a period before a new timestamp/assessment heading.
    line=text.rfind('\n',start,position)+1
    if line>start:
        prefix=text[line:position].strip()
        if not prefix or re.match(r'^(?:for\s+the\s+)?(?:assessment|observation|labou?r observations?|supportive care|baby observations?|fetal observations?)\b',prefix,re.I):start=line
    return start


def clause_start(text,candidate,previous,base):
    """Separate a second time-bearing clause, retaining its subject words."""
    if previous is None or previous['start']<base:return base
    lo=previous['end'];between=text[lo:candidate['start']]
    # Common ASR clause starts, not a list of specific timestamps/measurements.
    matches=list(re.finditer(r'(?<!\w)(?:(?:and\s+|but\s+)?(?:this|that|the|her|his|their|she|he|they|we|i)\b|at\b)',between,re.I))
    if matches:
        # Prefer a full new subject phrase; otherwise use the introducing "at".
        subjects=[m for m in matches if not re.fullmatch('at',m.group(),re.I)]
        m=subjects[0] if subjects else matches[-1]
        return lo+m.start()
    return candidate['start']


def role_for(text,candidate,start):
    if candidate['kind']=='duration':return 'duration','Elapsed duration; not an observation clock.'
    prefix=text[start:candidate['start']].lower()
    # Recognize explicit dictation-time language, not merely "I recorded pulse".
    if re.search(r'\b(?:recording|dictat(?:ing|ion)|documentation)\s+(?:(?:this|it|now)\s+)?(?:time\s+(?:is|was)\s+|(?:is|was)\s+)?(?:at\s*)?$',prefix) or re.search(r'\b(?:recorded|documented)\s+(?:this|it|the note)\s+at\s*$',prefix):
        return 'recording','Explicit recording/documentation time; not used as an observation boundary.'
    if re.search(r'\b(?:will|plan(?:ned)? to|scheduled|next assessment|next observation)\b',prefix):return 'planned','Explicit future/planned event; not used as an observation boundary.'
    if re.search(r'\b(?:administered|dose given|membranes ruptured|rupture occurred)\b',prefix):return 'event','Explicit event time; retained without starting a general observation block.'
    if re.search(r'\b(?:supportive care|companion|posture|sitting|oral fluid|pain relief)\b',prefix):return 'supportive_care','Supportive-care time starts/continues an observation block.'
    return 'observation','Clock treated as an observation boundary under continuous-time mode; review unusual contexts.'


def split_transcript(text):
    if not isinstance(text,str) or not text.strip():raise ValueError('Enter a transcript first.')
    if len(text)>12000:raise ValueError('Automatic segmentation accepts up to 12,000 characters; nothing was truncated.')
    started=time.monotonic();candidates=scan_times(text);anchors=[];audit=[];previous=None
    for c in candidates:
        base=sentence_start(text,c['start'],candidates)
        start=clause_start(text,c,previous,base)
        role,reason=role_for(text,c,start)
        audit.append(dict(c,role=role,reason=reason,uncertain=c['status']!='explicit'))
        if c['kind']!='duration':previous=c
        if role not in ('observation','supportive_care'):continue
        current=anchors[-1]['candidate'] if anchors else None
        # Adjacent references to the same clock continue one block. A later
        # return to an earlier clock after another time stays a separate block.
        if current and c['value'] and c['value']==current['value'] and c['status']==current['status']:continue
        # A new invalid/ambiguous clock is still a boundary; never carry the old
        # time across it. Same-clause overlap is surfaced instead of dropping text.
        if anchors and start<=anchors[-1]['start']:start=c['start']
        anchors.append({'start':start,'candidate':c})
    # Prefix without a usable timestamp remains one unknown block, not 50 sentences.
    if not anchors or anchors[0]['start']>0:
        if not anchors or text[:anchors[0]['start']].strip():anchors.insert(0,{'start':0,'candidate':None})
        else:anchors[0]['start']=0
    segments=[]
    for i,a in enumerate(anchors):
        end=anchors[i+1]['start'] if i+1<len(anchors) else len(text)
        c=a['candidate'];status='unknown';value='';source=''
        if c:
            status='uncertain' if c['status']=='ambiguous' else c['status']
            value=c['value'];source=c['source']
        segments.append({'id':i+1,'start':a['start'],'end':end,'text':text[a['start']:end], 'date':'','time':value,'time_source':source,'status':status,'reason':'All following untimed text belongs to this observation until the next different observation time.','confirmed':False,'candidate_id':c['id'] if c else None,'time_audit':[x for x in audit if a['start']<=x['start']<end]})
    if ''.join(s['text'] for s in segments)!=text:raise ValueError('Text coverage check failed; original text was not changed.')
    return {'segments':segments,'transcript':text,'model':llm.MODEL,'segmentation_method':'continuous-clock-boundaries-v4','processing_seconds':round(time.monotonic()-started,2),'coverage_complete':True,'assignment_validated':True,'candidate_count':len(candidates),'candidates':candidates,'assignment_attempts':[],'audit_warnings':[],'profile':'continuous-time-v4'}
