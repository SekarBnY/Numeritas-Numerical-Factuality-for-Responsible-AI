"""Post-hoc guarded treatment. No gold, audit records or archived predictions needed at inference."""
import re, json, math, collections, time, unicodedata
from decimal import Decimal
from functools import lru_cache
from copy import deepcopy
from difflib import SequenceMatcher
import copy
import importlib.util
from . import _frontend as reference
from .decision import choose_cell
_spec=importlib.util.spec_from_file_location(__package__+'._recovery_frontend',reference.__file__)
_recovery=_spec.loader.create_module(_spec)
if _recovery is None:
    _recovery=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_recovery)
V=vars(_recovery)
original={k:V[k] for k in ['axis2','schema2','schema2_cached','label_candidates','local_maps2','maps2','n2','h2','repair_envelope','clean_focus2','natural2','claimnum2','align2','select_target2']}
# Rebind modified functions to V3 namespace; freeze choose_cell and weights.
engine=V['choose_cell']; cfg=copy.deepcopy(V['CFG']); assert cfg=={'w_context':.5,'min_score':.25,'margin':.5}
# Strip bibliographic footnotes, retain all semantic conditions and labels.
def clean_label(s):
    s=str(s or '');s=re.sub(r'~?\\(?:cite\w*|tnote|footnote|ref)\s*\{[^{}]*\}','',s)
    s=re.sub(r'\\(?:alpha|beta|gamma|delta|eta|theta|mu|sigma|omega|rho|lambda|phi|pi)\b',lambda m:{'alpha':'α','beta':'β','gamma':'γ','delta':'δ','eta':'η','theta':'θ','mu':'μ','sigma':'σ','omega':'ω','rho':'ρ','lambda':'λ','phi':'φ','pi':'π'}[m[0][1:]],s)
    s=re.sub(r'\\(?:textrm|text|mathrm|textbf|emph)\s*\{([^{}]*)\}',r'\1',s)
    s=re.sub(r'\(ours\)', '', s,flags=re.I)
    s=V['surface'](s)[0]
    s=re.sub(r'\\(?:times|cdot)\s*','×',s)
    return s.strip()
def labelkey(s):
    s=clean_label(s).casefold();s=re.sub(r'\s*[\[(](?:%|a\.u\.|s|ms|kg|mm|m|k|hz)[\])]\s*$','',s,flags=re.I)
    s=re.sub(r'\b(?:number of|no\. of)\b|#',' ',s)
    s=re.sub(r'\b(?:the|parameter|measure|metric|methods?|models?|network|dataset|configuration|result|value|version|layer)\b',' ',s)
    s=re.sub(r'\bfrom [a-z]+ et al\.?$','',s)
    s=re.sub(r'\b(?:dist)\.?\b','distance',s)
    s=re.sub(r'\b(?:per)\b','/',s)
    s=re.sub(r'\baccuracies\b','accuracy',s)
    s=re.sub(r'\bdeviations\b','deviation',s)
    s=re.sub(r'\b(?:mean|average) value\b','mean',s)
    s=re.sub(r'[^\w]+',' ',s);return ' '.join(s.split())
def label_forms(s):
    q=clean_label(s); forms={labelkey(q)}
    # Parenthetical acronym only, not dropping numeric experimental conditions.
    for m in re.finditer(r'\(([A-Za-z][A-Za-z0-9_]{1,7})\)',q):
        forms.add(labelkey(m[1])); forms.add(labelkey(q[:m.start()]+q[m.end():]))
    # For row/column labels containing a trailing numeric qualifier, keep full form; short form only
    # via candidate uniqueness and reject if claim itself contains a contradictory numeric qualifier.
    if re.search(r'\([^)]*\d[^)]*\)\s*$',q):
        forms.discard(labelkey(re.sub(r'\s*\([^()]*\)\s*$','',q)))
    forms.discard('');return forms

def axis(x):
    base=original['axis2'](x); t=x['table'];out=[]
    # If a leading identifier/index column is followed by a unique all-text descriptive column,
    # use that column as an additional row alias, not as a data metric. Never change coordinates.
    rows=base[0];extra=None
    if len(t)>2 and len(t[0])>=3 and all(len(t[i])>1 for i,_ in rows):
        a=[str(t[i][0]) for i,_ in rows]; b=[str(t[i][1]) for i,_ in rows]
        if all(re.fullmatch(r'\s*(?:\([ivxlcdm]+\)|\d+)\s*',v,re.I) for v in a) and all(v.strip() and original['n2'](v) is None for v in b) and len(set(b))==len(b):extra=1
    for i,v in rows:out.append((i,clean_label(t[i][extra] if extra is not None else v)))
    return [out,[(j,clean_label(v)) for j,v in base[1] if j!=extra]]

def labels(s,items):
    a=label_forms(s);k=labelkey(s); raw=clean_label(s)
    hits=[i for i,b in items if k and k==labelkey(b)]
    if hits:return hits
    hits=[i for i,b in items if a & label_forms(b)]
    if hits:return hits
    # Safe acronym expansion only where a source acronym is explicitly spelled in claim.
    # A qualifier can be omitted only if the abbreviated axis match is unique; no numeric comparisons.
    hits=[]
    for i,b in items:
        bk=labelkey(b)
        short=labelkey(re.sub(r'\s*\([^()]*\)\s*$','',clean_label(b)))
        if k and short==k and short!=bk and not re.search(r'\d',raw.replace(clean_label(b).split('(')[0],'')):
            hits.append(i)
    if hits:return hits
    return original['label_candidates'](s,items)

# Explicit scientific exponent syntax, including superscript minus; do not infer ranges or scales.
def n4(s,decimal_comma=False,allow_count=False):
    s=str(s)
    s=re.sub(r'(?<=10)([⁻⁺⁰¹²³⁴⁵⁶⁷⁸⁹]+)',lambda m:'^'+m[0].translate(str.maketrans('⁻⁺⁰¹²³⁴⁵⁶⁷⁸⁹','-+0123456789')),s)
    s=s.replace('−','-');return original['n2'](s,decimal_comma,allow_count)

def h4(s):return original['h2'](clean_label(s))
# Schema uses cleaned labels and source-explicit units only. Context does NOT infer missing %.
def schema(x):
    t=x['table'];r,c=axis(x);fs={};units={};base,bu=original['schema2'](x)
    for i,rl in r:
      for j,cl in c:
        if j>=len(t[i]):continue
        candidates=[k for k in base if k[:2]==(i,j)]; n=n4(t[i][j],allow_count=V['count_schema'](rl,cl))
        if len(candidates)==1:
            f=candidates[0];u=f[3];val=f[2]
            # Recover only a new explicit header unit missing before (e.g. footnote suffix).
            hu={u for u in (h4(rl),h4(cl)) if u}
            if len(hu)>1 or (u and hu and u not in hu):continue
            if not u and len(hu)==1:u=next(iter(hu))
        elif n and (i,j) not in bu:continue
        elif n and bu.get((i,j)) is not None:
            val=n[0];u=n[1] or bu.get((i,j)) or ''
        else:continue
        units[i,j]=u;fs[i,j,val,u]={'row':i,'col':j,'raw_value':t[i][j],'row_label':rl,'column_label':cl}
    return fs,units

# Unique source spans without editing factual text. For paraphrases, require a unique numeric token
# and contextual lexical overlap; preserve condition validation; never use table values here.
def normalized_words(s):return re.findall(r'\w+',clean_label(s).casefold())
def num_spans(text,n):
    if not isinstance(n,str) or not n:return []
    a,idx=V['surface'](text); b,_=V['surface'](n);b=b.strip();res=[]
    if not b:return []
    for m in re.finditer(re.escape(b),a):
        left=a[:m.start()];right=a[m.end():]
        if re.search(r'[\w.,]$',left) or re.match(r'[\w]|[.,]\d',right):continue
        res.append((idx[m.start()][0],idx[m.end()-1][1]))
    return res

def recover_env(summary,ext):
    e=original['repair_envelope'](summary,ext)
    if not isinstance(e,dict):return e
    raw={c.get('id'):c for c in ext.get('claims',[]) if isinstance(c,dict)}
    ss=V['sentence_spans'](summary)
    for c in e.get('claims',[]):
        if not isinstance(c,dict) or c.get('kind')!='direct':continue
        orig=raw.get(c.get('id'),{}); n=orig.get('number_text',''); q=orig.get('quote','')
        if not n or not isinstance(q,str):continue
        # Keep already valid verbatim quote and condition; only recover if necessary.
        valid=V['NAT']['quote_span'](summary,c.get('quote','')) and c.get('number_text') and c['number_text'] in c['quote']
        cond=orig.get('condition','') or ''
        condvalid=not cond or (V['NAT']['quote_span'](summary,c.get('condition_quote','')) and V['NAT']['ordered_tokens'](V['NAT']['condition_tokens'](c.get('condition','')),V['NAT']['condition_tokens'](c.get('condition_quote',''))))
        if valid and condvalid:continue
        # Find matching numeric literal in original prose; use local lexical evidence to
        # disambiguate repeated numerals. No table cell values used.
        cand=[];qt=set(normalized_words(q)); nt=set(normalized_words(n));qt-=nt
        if not qt:continue
        for a,b in num_spans(summary,n):
            sent=next(((i,j,s) for i,j,s in ss if i<=a<b<=j),None)
            if not sent:continue
            i,j,s=sent;words=set(normalized_words(s)); overlap=len(qt&words)/max(1,len(qt))
            if len(qt&words)<2 or overlap<.60:continue
            # Preserve explicit conditions; a shared condition can be anchored elsewhere in
            # the prose only if uniquely stated. Generic prefix "layer" may be elided only
            # when the remaining exact named setting is present in the target sentence.
            newcond=cond;cq=''
            if cond:
                if V['NAT']['ordered_tokens'](V['NAT']['condition_tokens'](cond),V['NAT']['condition_tokens'](s)):cq=s
                else:
                    exact=V['restore'](summary,cond)
                    if exact:cq=exact;newcond=exact
                    else:
                        short=re.sub(r'^(?:the\s+)?(?:layer|configuration|setting)\s+','',cond,flags=re.I)
                        z=V['restore'](s,short) if short!=cond else None
                        if z and short:cq=s;newcond=z
                        else:
                            cq=V['restore'](summary,orig.get('condition_quote',''))
                            if not cq or not V['NAT']['ordered_tokens'](V['NAT']['condition_tokens'](cond),V['NAT']['condition_tokens'](cq)):continue
            # Local numerical-token context matters in coordinated lists with repeated values.
            near=summary[max(i,a-32):min(j,b+32)];nw=set(normalized_words(near));
            score=len(qt&nw)/max(1,len(qt))
            # Metric phrase occurrence near the numeric token (allow plural and "number of").
            metric=labelkey(orig.get('metric','')); near_key=labelkey(near)
            if metric and re.search(r'(?<!\w)'+re.escape(metric)+r'(?!\w)',near_key):score+=.3
            if metric and re.search(r'^'+re.escape(metric)+r'(?!\w)',labelkey(summary[b:min(j,b+30)])):score+=.5
            # Explicit subject in the containing sentence helps distinguish identical clauses in separate sentences.
            ekey=labelkey(orig.get('entity','')); skey=labelkey(s)
            if ekey and re.search(r'(?<!\w)'+re.escape(ekey)+r'(?!\w)',skey):score+=.35
            cand.append((score,a,b,i,j,s,cq,newcond))
        cand.sort(reverse=True,key=lambda t:t[0])
        if not cand or (len(cand)>1 and cand[0][0]-cand[1][0]<.20):continue
        _,a,b,i,j,s,cq,cond=cand[0]
        # Use numeric token alone if unique; otherwise minimally expand exact span until unique.
        lo,hi=a,b
        while summary.count(summary[lo:hi])!=1 and (lo>i or hi<j):
            lo=max(i,lo-1);hi=min(j,hi+1)
        quote=summary[lo:hi]
        if not V['NAT']['quote_span'](summary,quote):continue
        c.update(quote=quote,number_text=summary[a:b],condition=cond,condition_quote=cq)
    # Reject a claimed same-field relation when both independently named fields differ
    # and the verbatim relation is a comparison/contrast, rather than coreference.
    # Leave the valid relation/anchor algorithm untouched.
    byid={c.get('id'):c for c in e.get('claims',[]) if isinstance(c,dict)};links=[]
    for link in e.get('links',[]):
        if not isinstance(link,dict):links.append(link);continue
        a=byid.get(link.get('a'),{}); b=byid.get(link.get('b'),{}); field=link.get('field');q=link.get('quote','')
        p1=labelkey(a.get(field,'')) if isinstance(field,str) else '';p2=labelkey(b.get(field,'')) if isinstance(field,str) else '';qk=labelkey(q)
        if field in ('entity','metric') and p1 and p2 and p1!=p2 and re.search(r'\b(?:outperform\w*|exceed\w*|compar\w*|versus|vs|whereas|in contrast|unlike)\b',q,re.I) and all(re.search(r'(?<!\w)'+re.escape(p)+r'(?!\w)',qk) for p in (p1,p2)):
            continue
        links.append(link)
    e['links']=links
    return e

# Recovery mapping only from label identity / explicit condition, never numeric value.
def maps(x,summary,cs,raw):
    old,trace=original['maps2'](x,summary,cs,raw)
    local,limits=original['local_maps2'](x,cs)
    # local_maps2 uses enhanced axis + labels. Override stale LLM mapping only with unique
    # explicit labels. Context may expand a generic metric label if both caption and source
    # text establish the compound phrase (e.g. "receptive field size").
    ax=axis(x)
    for c in cs:
        cid=c['id']; m=local.get(cid)
        if not m and c.get('kind')=='direct':
            metric=labelkey(c.get('metric','')); cond=c.get('condition','');cap=labelkey(x.get('caption',''));ctx=labelkey(x.get('context',''))
            possible=[]
            if metric and metric in cap:
                for k in (0,1):
                    for i,l in ax[k]:
                        lkey=labelkey(l)
                        if not lkey or lkey not in ('size','length','width','height','count','rate','time','distance'):continue
                        if not re.search(r'(?<!\w)'+re.escape(metric+' '+lkey)+r'(?!\w)',ctx):continue
                        settings=labels(cond,ax[1-k])
                        if not settings:
                            # Extracted entity may include the setting as a suffix; require literal
                            # label in the claim quote and a named global subject in the caption.
                            ek=labelkey(c.get('entity','')); qk=labelkey(c.get('quote',''))
                            settings=[j for j,l in ax[1-k] if labelkey(l) and ek.endswith(' '+labelkey(l)) and re.search(r'(?<!\w)'+re.escape(labelkey(l))+r'(?!\w)',qk) and ek[:-len(labelkey(l))].strip() in cap]
                        for j in settings:
                            coord=(i,j) if k==0 else (j,i)
                            possible.append(dict(id=cid,row=coord[0],col=coord[1],entity_axis='column' if k==0 else 'row',reason='caption and source context expand metric label; unique condition'))
            if not possible:
                # A composite column can combine entity and metric (e.g. Model Metric[unit]).
                ent=labelkey(c.get('entity','')); mts=label_forms(c.get('metric',''))
                for k in (0,1):
                    for i,l in ax[k]:
                        lk=labelkey(l)
                        if not ent or not any(lk==ent+' '+a or lk==a+' '+ent for a in mts):continue
                        for j in labels(cond,ax[1-k]):
                            ij=(i,j) if k==0 else (j,i)
                            possible.append(dict(id=cid,row=ij[0],col=ij[1],entity_axis='row' if k==0 else 'column',reason='unique composite metric and condition'))
            if not possible and 'background' in ctx+' '+cap and 'accept' in ctx+' '+cap:
                # Common domain abbreviation, grounded by source wording; no numerical comparisons.
                mkey=labelkey(c.get('metric',''))
                if re.fullmatch(r'background (?:event[s]? )?(?:acceptance|accepted)(?: rate)?',mkey):
                    for k in (0,1):
                        for i,l in ax[k]:
                            if labelkey(l) not in ('b g accepted','bg accepted'):continue
                            for j in labels(c.get('entity',''),ax[1-k]):
                                ij=(i,j) if k==0 else (j,i)
                                possible.append(dict(id=cid,row=ij[0],col=ij[1],entity_axis='column' if k==0 else 'row',reason='source-context abbreviation and unique entity'))
            if len(possible)==1:m=possible[0]
        if not m:continue
        if any(m[['row','col'][k]]!=idx for k,idx in limits.get(cid,[])):continue
        old[cid]=m
    return old,trace

# Set V3 functions only; original reference notebook is not modified.
V.update(axis2=axis,label_candidates=labels,n2=n4,h2=h4,schema2=schema,repair_envelope=recover_env,maps2=maps)
assert V['choose_cell'] is engine and V['CFG']==cfg

def select_stable(x,rows):
    # Target locator is an evaluation interface only, never passed to extraction or scoring.
    # If a unique exact verbatim target quote exists, prefer it to mere overlap with another
    # claim span. This prevents an added neighbor from masking a previously valid target.
    target=x.get('target_quote','')
    exact=[r for r in rows if r.get('kind')=='direct' and r.get('quote')==target and V['NAT']['quote_span'](x['summary'],target)]
    return exact[0] if len(exact)==1 else V['select_target2'](x,rows)

def canonical(x,f):
    if not f:return None
    f=tuple(f);fs,_=schema(x)
    if f in fs:return f
    matches=[g for g in fs if g[:3]==f[:3] and (not f[3] or f[3]==g[3])]
    return matches[0] if len(matches)==1 else f

def conflict_focus(x,q):
    # Explicit reporting focus in a separate clause must not contradict a newly grounded cell.
    # This is an extra recovery safety gate, not a change to C2's frozen scoring engine.
    f=q.get('cell') or q.get('aligned_tuple')
    if not f:return False
    span=V['NAT']['quote_span'](x['summary'],q.get('quote',''))
    if not span:return True
    ax=axis(x);origax=original['axis2'](x)
    target=next((s for a,b,s in V['sentence_spans'](x['summary']) if a<=span[0]<b),'')
    # Do not let a recovered mapping silently replace a unique explicit source label in
    # the target sentence with an extracted focus/condition from a different sentence.
    for k in (0,1):
        hits=set(V['mentions'](target,ax[k])+V['mentions'](target,origax[k]))
        if len(hits)==1 and f[k] not in hits:return True
    pieces=[s for a,b,s in V['sentence_spans'](x['summary']) if b<=span[0]]
    # Input context is used ONLY if it explicitly declares reporting focus, not all prose.
    pieces+= [x.get('context','')] if len(x.get('context',''))<250 else []
    for text in pieces:
        if not V['FOCUS_RE'].search(text):continue
        hits=set()
        for k in (0,1):
            for i in V['mentions'](text,ax[k])+V['mentions'](text,origax[k]):hits.add((k,i))
        if len(hits)==1:
            k,i=next(iter(hits))
            if f[k]!=i:return True
    return False

def guard(x,new,old):
    fs,_=schema(x); a=old.get('action','unassessed');b=new.get('action','unassessed');nf=canonical(x,new.get('cell'));of=canonical(x,old.get('cell'));q=new.get('aligned_tuple');m=new.get('grounding') or {};direct=m.get('reason','') in ('unique normalized labels/condition','caption and source context expand metric label; unique condition','unique composite metric and condition','source-context abbreviation and unique entity')
    if a in ('preserve','repair'):
        # Retain verified baseline result on disagreement; change an existing repair ONLY
        # if an absent scalar has a newly explicit coordinate and the frozen engine chooses
        # value-only correction there. No change based on known expected answer.
        if a=='repair' and b=='repair' and nf!=of and q and direct and nf in fs and tuple(q[:2])==nf[:2] and of and of[:2]!=nf[:2] and not any(k[2]==q[2] and k[3]==q[3] for k in fs) and not conflict_focus(x,new):
            return dict(new,treatment='explicit-coordinate repair recovery')
        if a==b and nf==of:return dict(new,treatment='agreement')
        return dict(old,treatment='retain baseline on disagreement')
    if b=='abstain' and a=='unassessed':return dict(new,treatment='explicit safe decision recovery')
    if b=='preserve' and nf in fs and direct and not conflict_focus(x,new):return dict(new,treatment='recover exact source-supported tuple')
    if a=='abstain' and b=='repair' and nf in fs and q and direct and nf[:2]==tuple(q[:2]) and len(new.get('candidates',[]))==1 and not any(k[2]==q[2] and k[3]==q[3] for k in fs) and not conflict_focus(x,new):
        bad=[z for z in old.get('cross_cues',[]) if len(z)>=6 and re.search(r'\b(?:outperform\w*|exceed\w*|compar\w*|versus|vs|whereas|in contrast|unlike)\b',z[5],re.I)]
        if bad and not new.get('cross_cues') and not any(c.get('conflict') for c in new.get('candidates',[])) and old.get('reason')=='contradictory evidence':return dict(new,treatment='recover sole candidate after rejecting comparative false relation')
    if a=='unassessed' and b=='repair' and nf in fs and q and direct and nf[:2]==tuple(q[:2]) and not any(k[2]==q[2] and k[3]==q[3] for k in fs) and not conflict_focus(x,new):return dict(new,treatment='recover absent scalar at explicit coordinate')
    return dict(old,treatment='withhold on disagreement or insufficient independently grounded evidence')

def recover(x,raw):
    old,_=reference.natural2(x,copy.deepcopy(raw))
    new,trace=V['natural2'](x,copy.deepcopy(raw))
    byold={q['claim_id']:q for q in old};bynew={q['claim_id']:q for q in new}
    result=[]
    for cid in dict.fromkeys([*byold,*bynew]):
        o=byold.get(cid,dict(claim_id=cid,quote=bynew.get(cid,{}).get('quote',''),kind='direct',action='unassessed',cell=None,reason='rejected extraction'))
        n=bynew.get(cid,dict(claim_id=cid,quote=o.get('quote',''),kind=o.get('kind','direct'),action='unassessed',cell=None,reason='rejected extraction'))
        result.append(guard(x,n,o))
    return result,trace,new
