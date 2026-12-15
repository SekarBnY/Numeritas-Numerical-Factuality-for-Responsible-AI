"""Frozen V3 front-end, extracted verbatim from notebook cell 8 (except imports)."""
import re, json, math, collections, time, unicodedata
from decimal import Decimal
from functools import lru_cache
from copy import deepcopy
from difflib import SequenceMatcher
from ._reference import *
# V2: preserve V1 namespace and replace only the front-end evidence interfaces.
import unicodedata
from difflib import SequenceMatcher
V1_SCHEMA=schema; V1_NAT=revised_natural; V1_GROUND=revised_grounding
V1_NUM=NAT['number']; V1_UNIT=dict(NAT['UNIT_MAP']); V1_H=NAT['header_unit']
UNIT2={**V1_UNIT,'meter':'m','meters':'m','metre':'m','metres':'m','centimeters':'cm','centimetres':'cm','millimeters':'mm','milliseconds':'ms','hours':'h','arcsec':'arcsec','arcseconds':'arcsec','arcsecond':'arcsec','percent':'%','percentage':'%','cases':'cases','case':'cases','observations':'observations','observation':'observations','users':'users','user':'users'}
UP2='|'.join(re.escape(k) for k in sorted(UNIT2,key=len,reverse=True))
COUNT2=set(NAT['COUNT_UNITS'])|{'cases','observations','users'}
NUM2=r'[+-]?(?:\d+(?:[.,]\d+)*|\.\d+)(?:[eE][+-]?\d+)?'
def valstr(d):return format(d.normalize(),'f') if d else '0'
def n2(s,decimal_comma=False,allow_count=False):
    s=NAT['numeric_clean'](str(s)).strip();s=unicodedata.normalize('NFKC',s).replace('−','-')
    s=re.sub(r'\\(?:times|cdot)\s*','×',s);s=re.sub(r'\s*[×x]\s*10\s*\^?\s*\{?([+-]?\d+)\}?',r'e\1',s)
    # Explicit scaled counts only; capital M/K and word forms are not physical SI units.
    if allow_count:
        m=re.fullmatch(r'('+NUM2+r')\s*(M|K|million|thousand|billion)(?:\s+(?:observations|instances|cases|users))?',s)
        if m:
            n=n2(m[1],decimal_comma,False)
            if n and not n[1]:return valstr(Decimal(n[0])*{'M':10**6,'K':1000,'million':10**6,'thousand':1000,'billion':10**9}[m[2]]),''
    m=re.fullmatch(r'('+NUM2+r')\s*(?:-\s*)?('+UP2+r')?',s,re.I)
    if not m:return None
    if m[2] in ('M','K'):return None
    a=m[1];u=UNIT2[m[2].casefold()] if m[2] else ''
    if ',' in a:
        if re.fullmatch(r'[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:[eE][+-]?\d+)?',a) and not decimal_comma:a=a.replace(',','')
        elif '.' not in a and a.count(',')==1 and (decimal_comma or len(a.split(',')[-1]) in (1,2)):a=a.replace(',','.')
        else:return None
    try:
        d=Decimal(a)
        if not d.is_finite() or abs(d.adjusted())>100:return None
        return valstr(d),u
    except Exception:return None

def h2(s):
    m=re.search(r'[\[(]\s*('+UP2+r')\s*[\])]\s*$',NAT['clean'](s),re.I)
    return UNIT2[m[1].casefold()] if m else '%' if re.match(r'^\s*%\s+\w',NAT['clean'](s)) else ''
def count_schema(*labels):return bool(re.search(r'\b(?:count|number of|total|observations|instances|cases|users|num\w*)\b',' '.join(labels),re.I))
def cap_unit(cap):
    s=NAT['clean'](cap);hits={UNIT2[m[1].casefold()] for m in re.finditer(r'(?:\(\s*in\s+|\b(?:values|metrics|results|measurements|scores)\s+(?:are\s+|reported\s+|expressed\s+)?in\s+|\bunits?\s*[:=]\s*)('+UP2+r')(?=\s*[).,;]|\s*$)',s,re.I)}
    return next(iter(hits)) if len(hits)==1 else None if len(hits)>1 else ''
def axis2(x):
    tab=x['table'];r,c=axes_lists(x)
    # A dedicated second row consisting only of unit markers is header metadata, not data.
    if len(tab)>2 and len(tab[1])==len(tab[0]) and all(re.fullmatch(r'\s*\([^()]+\)\s*',str(t)) for t in tab[1][1:]):
        r=[(i,v) for i,v in r if i!=1];c=[(j,str(v)+' '+str(tab[1][j])) for j,v in c]
    return [r,c]
@lru_cache(maxsize=512)
def schema2_cached(tj,cap):
    t=json.loads(tj);x={'table':t,'caption':cap};r,c=axis2(x);r=dict(r);c=dict(c);fs={};units={};globalu=cap_unit(cap)
    # Do not inherit a caption-wide unit into explicitly incompatible rows/columns.
    # A global declaration coexists with an explicit local override only when there is no conflict.
    for i,rl in r.items():
        for j,cl in c.items():
            if j>=len(t[i]):continue
            raw=t[i][j];local={u for u in (h2(rl),h2(cl)) if u};cnt=count_schema(rl,cl)
            column=[str(t[k][j]) for k in r if j<len(t[k])];dec=any(re.fullmatch(r'[+-]?\d+,\d{1,2}',v.strip()) for v in column) and not any(re.fullmatch(r'[+-]?\d+\.\d+',v.strip()) for v in column)
            n=n2(raw,dec,cnt)
            if len(local)>1 or globalu is None:units[i,j]=None;continue
            hu=next(iter(local),''); explicit=n[1] if n else ''
            if explicit and hu and explicit!=hu:units[i,j]=None;continue
            if globalu and (explicit or hu) and globalu!=(explicit or hu):units[i,j]=None;continue
            # Caption may describe a subset: only accept explicit global phrases, and do not apply to counts.
            u=explicit or hu or (globalu if not cnt else '')
            units[i,j]=u
            if n:fs[i,j,n[0],u]={'row':i,'col':j,'raw_value':raw,'row_label':rl,'column_label':cl}
    return fs,units

def schema2(x):return schema2_cached(dump(x['table']),x.get('caption',''))
def normlabel2(s):
    s=unicodedata.normalize('NFKC',NAT['clean'](s or '')).casefold()
    s=re.sub(r'\\\(([\w_]+)\\\)',r'\1',s);s=re.sub(r'\bmean reciprocal rank\b','mrr',s);s=re.sub(r'\brecall at\s+(\d+)\s*\(r@\1\)',r'r@\1',s);s=re.sub(r'\brecall at\s+(\d+)\b',r'r@\1',s)
    s=re.sub(r'\b(?:f[ -]?1)[ -]score\b','f1',s);s=re.sub(r'\b(?:f[ -]?measure)\b','f-measure',s)
    if h2(s):s=re.sub(r'\s*[\[(][^\[\]()]+[\])]\s*$','',s)
    s=re.sub(r'\s+(?:metric|measure|result|model|method|dataset|block|score|value|class)$','',s);s=re.sub(r'^(?:the|a|an)\s+','',s)
    s=re.sub(r'^(?:using|with)\s+','',s)
    s=re.sub(r'\b(?:all) blocks?\b','all',s)
    s=re.sub(r'^excluding (.+?) blocks?$' ,r'no \1',s)
    s=re.sub(r'^(?:total|number of) observations$','observations',s)
    s=re.sub(r'^number of unique users$','unique users',s)
    s=re.sub(r'^(?:percentage (?:of |labeled )?positive(?: cases)?|% positive)$','positive percentage',s)
    s=re.sub(r'^(?:train|training)(?: set| split)?(?: f1(?:-score)?)?$','train',s)
    s=re.sub(r'^(?:test|testing)(?: set| split)?(?: f1(?:-score)?)?$','test',s)
    s=re.sub(r'^(?:dev|development)(?: set| split)?(?: f1(?:-score)?)?$','dev',s)
    # Explicit augmentation + ratio can be combined without guessing a missing setting.
    rat=re.search(r'(?<!\d)(\d+:\d+)(?!\d)',s)
    if rat and re.search(r'\baugmentation\b',s):
        neg=bool(re.search(r'\b(?:without|no)\s+(?:data\s+)?augmentation\b',s));pos=bool(re.search(r'\b(?:with\s+)?(?:data\s+)?augmentation\b',s))
        if neg or pos:s=('no augmentation ' if neg else 'augmentation ')+rat[1]
    return re.sub(r'[^\w@:+./-]+',' ',s).strip()
def label_candidates(s,items):
    a=normlabel2(s)
    if not a:return []
    return [i for i,b in items if normlabel2(b)==a]
def local_maps2(x,cs):
    ls=axis2(x);out={};constraints={}
    for c in cs:
        if c['kind']!='direct':continue
        ids=c['id'];fields={f:[label_candidates(c.get(f,''),a) for a in ls] for f in ('entity','metric','condition')}
        # A condition can resolve an otherwise generic axis; never discard a uniquely matched condition.
        cc=[(k,i) for k,a in enumerate(fields['condition']) for i in a]
        constraints[ids]=cc if len(cc)==1 else []
        poss=set()
        for k in (0,1):
            for i in fields['entity'][k]:
                other=set(fields['metric'][1-k])|set(fields['condition'][1-k]);
                if fields['metric'][1-k] and fields['condition'][1-k] and set(fields['metric'][1-k])!=set(fields['condition'][1-k]):continue
                for j in other:
                    coord=(i,j) if k==0 else (j,i)
                    if all(coord[a]==b for a,b in constraints[ids]):poss.add((*coord,k))
        # Both axis labels may be metric and condition, with a generic entity. Require unique exact pair.
        if not poss:
            for k in (0,1):
                for i in fields['metric'][k]:
                    for j in fields['condition'][1-k]:
                        coord=(i,j) if k==0 else (j,i)
                        poss.add((*coord,1-k))
        if len(poss)==1:
            i,j,k=next(iter(poss));out[ids]=dict(id=ids,row=i,col=j,entity_axis='row' if k==0 else 'column',reason='unique normalized labels/condition')
    return out,constraints

def payload2(x,cs,focus,only=None):
    # Lexical candidate retrieval only; no value, quote, or cell content. All axes remain visible.
    p=NAT['ground_payload'](x,cs,focus); ls=axis2(x)
    p['rows']=[dict(index=i,label=v) for i,v in ls[0]];p['columns']=[dict(index=i,label=v) for i,v in ls[1]]
    for c in p['claims']:
        if only is not None and c['id'] not in only:continue
        s=' '.join(normlabel2(c.get(k,'')) for k in ('entity','metric','condition'))
        c['label_candidates']={k:[i for _,i in sorted([(SequenceMatcher(None,s,normlabel2(v)).ratio(),i) for i,v in a],reverse=True)[:4]] for k,a in zip(('rows','columns'),ls)}
    if only is not None:p['claims']=[c for c in p['claims'] if c['id'] in only]
    return p

def maps2(x,summary,cs,raw_ground):
    local,limits=local_maps2(x,cs);old,trace=V1_GROUND(x,summary,cs,raw_ground or {})
    # Validated semantic mapping remains acceptable when unique labels do not contradict it.
    result={};axes=axis2(x);valid_axes=[dict(a) for a in axes]
    for c in cs:
        cid=c['id'];m=local.get(cid);o=old.get(cid)
        if m and o and (m['row'],m['col'])!=(o['row'],o['col']):
            trace.append(dict(id=cid,kind='conflicting semantic and exact mapping'));continue
        m=m or o
        if not m:continue
        if any(m[k] not in valid_axes[i] for i,k in enumerate(('row','col'))):continue
        if any(m[['row','col'][k]]!=idx for k,idx in limits.get(cid,[])):continue
        # Explicit entity or metric label, if unique, cannot silently be mapped to another index.
        bad=False
        for field in ('entity','metric','condition'):
            hits=[(k,i) for k,a in enumerate(axes) for i in label_candidates(c.get(field,''),a)]
            if len(hits)==1 and m[['row','col'][hits[0][0]]]!=hits[0][1]:bad=True
        if not bad:result[cid]=m
    return result,trace

def claimnum2(c,fs=None,m=None):
    cnt=count_schema(c.get('entity',''),c.get('metric',''))
    if m and fs:cnt=cnt or any(count_schema(v['row_label'],v['column_label']) for k,v in fs.items() if k[:2]==(m['row'],m['col']))
    n=n2(c['number_text'],allow_count=cnt)
    if n:return n
    if cnt:
        z=re.fullmatch(r'('+NUM2+r')\s*(million|thousand|billion)\s+(?:training|test|development|validation)\s+(observations|instances|cases|users)',c['number_text'],re.I)
        if z:return n2(z[1]+' '+z[2].lower(),allow_count=True)
    # Strict descriptor removal: only exact suffix of extracted metric (no range/ratio conversion).
    return NAT['claim_number'](c)
def align2(c,m,fs,units):
    if not m:return None,'unresolved semantic grounding'
    n=claimnum2(c,fs,m);ij=m['row'],m['col'];matches=[f for f in fs if f[:2]==ij]
    if not n:return None,'unparseable or non-scalar numeric expression'
    if len(matches)!=1:return None,'unresolved source cell'
    hu=matches[0][3];u=n[1] or hu
    if n[1] in COUNT2 and not hu and count_schema(fs[matches[0]]['row_label'],fs[matches[0]]['column_label'],c['metric']):u=''
    # Exact same-dimension conversions only; ratio-to-percent is intentionally not inferred.
    scales={'s':('time',Decimal(1)),'ms':('time',Decimal('.001')),'min':('time',Decimal(60)),'h':('time',Decimal(3600)),'m':('length',Decimal(1)),'cm':('length',Decimal('.01')),'mm':('length',Decimal('.001'))}
    if u!=hu:
        if u in scales and hu in scales and scales[u][0]==scales[hu][0]:return (*ij,valstr(Decimal(n[0])*scales[u][1]/scales[hu][1]),hu),'explicit same-dimension conversion'
        return None,'explicit unit mismatch or unspecified source unit'
    return (*ij,n[0],u),'aligned'

def filter2(c,q,f,fs):
    n=claimnum2(c)
    if not n or n[1] not in COUNT2:return True
    if q and q[3]:return f[3]==q[3]
    return count_schema(fs[f]['row_label'],fs[f]['column_label'],c['metric'])

# Reporting intent is not a measurement condition. Reclassify only a verbatim,
# non-overlapping explicit focus clause; never delete an actual setting qualifier.
def clean_focus2(summary,ext):
    ext=deepcopy(ext)
    if not isinstance(ext,dict):return ext
    for c in ext.get('claims',[]):
        if not isinstance(c,dict):continue
        cond=c.get('condition');cq=c.get('condition_quote');q=c.get('quote')
        if not cond or not isinstance(cq,str) or not isinstance(q,str):continue
        p=NAT['quote_span'](summary,cq);t=NAT['quote_span'](summary,q)
        if p and t and p[1]<=t[0] and FOCUS_RE.search(cq) and not NEG_RE.search(cq) and not any(re.search(r'\b(?:train(?:ing)?|test(?:ing)?|validation|development)\s+(?:set|split)\b',cq,re.I) for _ in [0]):
            c['condition']='';c['condition_quote']=''
    return ext

def select_target2(x,rows):
    q=find_target(x,rows)
    if q.get('reason')!='target missing or nonunique':return q
    loc=NAT['quote_span'](x['summary'],x['target_quote']);hits=[]
    if not loc:return q
    labels={normlabel2(l) for a in axis2(x) for _,l in a}
    for p in rows:
        sp=NAT['quote_span'](x['summary'],p['quote'])
        if not sp or p['kind']!='direct' or not (max(sp[0],loc[0])<min(sp[1],loc[1])):continue
        # A numeric qualifier embedded in an exact axis label is not the reported cell value.
        if normlabel2(p['quote']) in labels and p.get('aligned_tuple') is None:continue
        hits.append(p)
    return hits[0] if len(hits)==1 else q

def normalize_emission(f,x):
    # Common evaluator: infer missing unit from the source only if the numeric cell
    # at the exact coordinate has that value and there is no contradictory explicit unit.
    if f is None:return None
    f=tuple(f);fs,_=schema2(x)
    if f in fs:return f
    if not f[3]:
        matches=[c for c in fs if c[:3]==f[:3]]
        if len(matches)==1:return matches[0]
    return f
def natural2(x,run,allow_context=True,allow_cross=True):
    summary=x['summary'];fs,units=schema2(x);ls=axis2(x)
    if not run:return [],[{'reason':'missing cached run'}]
    try:cs,validlinks,validfocus,rej=NAT['validate_extraction'](summary,clean_focus2(summary,run['extraction']))
    except Exception as exc:return [],[{'reason':str(exc)}]
    maps,trace=maps2(x,summary,cs,run.get('grounding') or {}); aligned={c['id']:align2(c,maps.get(c['id']),fs,units)[0] for c in cs if c['kind']=='direct'}
    spans=sentence_spans(summary); out=[]
    for c in cs:
        cid=c['id'];q=aligned.get(cid); cu=[]; an=[]; pos=c['_span'];m=maps.get(cid)
        if c['kind']!='direct':out.append(dict(claim_id=cid,quote=c['quote'],kind=c['kind'],action='unassessed',cell=None,reason='non-direct scope'));continue
        # An independent reporting-focus clause must precede target and not overlap any claim.
        for a,b,s in spans:
            if b>pos[0] or any(max(a,o['_span'][0])<min(b,o['_span'][1]) for o in cs if o['kind']=='direct'):continue
            if not FOCUS_RE.search(s) or NEG_RE.search(s):continue
            hits=[(k,i) for k,items in enumerate(ls) for i in mentions(s,items)]
            if len(hits)==1:cu.append((*hits[0],s.strip()))
        # Accept cached focus only when grounded uniquely in an independent reporting-focus quote.
        for f in validfocus:
            if f['target']!=cid or not FOCUS_RE.search(f['quote']) or NEG_RE.search(f['quote']):continue
            hits=[(k,i) for k,items in enumerate(ls) if (i:=match_label(f['label'],items)) is not None]
            if len(hits)==1 and not any(hits[0]==a[:2] for a in cu):cu.append((*hits[0],f['quote']))
        # Directional relation: evaluate a later coreferent anchor counterfactually under each candidate.
        # Do not require the anchor to be supported under the original (possibly corrupted) shared label.
        if m:
            for o in cs:
                if o['id']==cid or o['kind'] not in ('direct','uncertain') or o['_span'][0]<pos[1]:continue
                # Only adjacent extracted claim; no arbitrary propagation across intervening claims.
                if any(z['id'] not in (cid,o['id']) and pos[1]<=z['_span'][0]<o['_span'][0] for z in cs):continue
                following=next((s for a,b,s in spans if a<=o['_span'][0]<b),o['quote'])
                between=summary[pos[1]:o['_span'][1]]; text=following if following!=next((s for a,b,s in spans if a<=pos[0]<b),'') else between
                if NEG_RE.search(text):continue
                el=bool(ENTITY_LINK.search(text));ml=bool(METRIC_LINK.search(text))
                if el==ml:continue
                field='entity' if el else 'metric'; orient=m.get('entity_axis');
                if orient not in ('row','column'):continue
                k=(0 if orient=='row' else 1) if field=='entity' else (1 if orient=='row' else 0)
                explicit_axes=[(ax,idx) for ax,items in enumerate(ls) for idx in mentions(text,items)]
                if len(explicit_axes)==1:k=1-explicit_axes[0][0]
                # Anchor's independent (non-shared) axis must be identifiable from its explicit label or clause.
                h=maps.get(o['id']);explicit=mentions(text,ls[1-k]);idx=explicit[0] if len(explicit)==1 else None
                if idx is None:
                    vals={match_label(o.get(v),ls[1-k]) for v in ('entity','metric','condition')};vals.discard(None)
                    if len(vals)==1:idx=next(iter(vals))
                # Prefer explicit labels, then existing validated axis mapping only.
                if idx is None and h:idx=h[['row','col'][1-k]]
                n=claimnum2(o,fs,maps.get(o['id']))
                if idx is None or n is None:continue
                an.append((k,idx,n[0],n[1],o['id'],text.strip()))
        # Retain validated, verbatim semantic links from the cached extractor too.
        # This supports coordinated lists and parallel reporting, not just pronoun templates.
        # A non-directional link may vote only through an independently source-supported anchor.
        if m and m.get('entity_axis') in ('row','column'):
            for l in validlinks:
                other=l['b'] if l['a']==cid else l['a'] if l['b']==cid else None
                if other is None:continue
                h=maps.get(other);a=aligned.get(other)
                if a not in fs or not h or h.get('entity_axis') not in ('row','column'):continue
                k=(0 if m['entity_axis']=='row' else 1) if l['field']=='entity' else (1 if m['entity_axis']=='row' else 0)
                hk=(0 if h['entity_axis']=='row' else 1) if l['field']=='entity' else (1 if h['entity_axis']=='row' else 0)
                if k!=hk:continue
                # Same anchor should not be counted twice by two extraction routes.
                if not any(z[0]==k and z[4]==other for z in an):an.append((k,a[1-k],a[2],a[3],other,l['quote']))
        # Count-type candidate filter is maintained for natural and structured inputs.
        n=claimnum2(c,fs,m)
        explicit=n[1] if n else ''
        if q is not None and explicit:explicit=q[3]
        res=choose_cell(q,fs,cu,an,allow_context=allow_context,allow_cross=allow_cross,explicit_unit=explicit,candidate_filter=lambda f:filter2(c,q,f,fs))
        # Validate count semantics on candidate, not by numerical similarity.
        if res['action']=='repair' and not filter2(c,q,res['cell'],fs):res.update(action='abstain',cell=None,reason='incompatible count descriptor')
        out.append(dict(claim_id=cid,quote=c['quote'],kind=c['kind'],aligned_tuple=q,grounding=m,alignment_status=align2(c,m,fs,units)[1],**res))
    return out,rej+trace
# Reconstruction is extractive: preserve exact original claim spans in a verified ledger;
# repairs are rendered from physical source coordinates, never by another generative model.
def verified_output(x,rows):
    fs,_=schema2(x);lines=[]; withheld=[]
    for r in rows:
        a=r['action']; f=tuple(r['cell']) if r.get('cell') else None
        if a in ('preserve','repair') and f in fs:
            m=fs[f];lines.append(dict(claim_id=r['claim_id'],action=a,original_quote=r['quote'],verified_statement=f"{m['row_label']} — {m['column_label']}: {f[2]}{(' '+f[3]) if f[3] else ''}.",row=f[0],col=f[1],raw_source=m['raw_value']))
        else:withheld.append(dict(claim_id=r['claim_id'],quote=r['quote'],reason=r['reason']))
    return dict(verified_statements=lines,withheld=withheld,verified_summary=' '.join(r['verified_statement'] for r in lines),note='Deterministic source statements, not fluent full-summary rewriting; non-numerical claims not verified.')
# V3 front-end only. Original V2 functions are retained in a separate namespace.
# Normalization maps every normalized character back to its original source span.
WRAP=re.compile(r'\\(?:textbf|mathbf|emph|textit|mathrm|texttt|mathcal|operatorname|rm|bf|it)\s*\{|\{\s*\\(?:bf|it|rm)\s+|\\[()\[\]]|\\(?=[_%#&{}])|[${}]')
def surface(s):
    s=str(s); out=[]; pos=[]; i=0
    while i<len(s):
        m=WRAP.match(s,i)
        if m:i=m.end();continue
        ch=s[i]; chars=unicodedata.normalize('NFKC',ch).translate(str.maketrans({'−':'-','–':'-','’':"'",'‘':"'",'“':'"','”':'"'}))
        # No removal of substantive punctuation, qualifiers or digits.
        for q in chars:
            if q.isspace():
                if out and out[-1]==' ':pos[-1]=(pos[-1][0],i+1);continue
                q=' '
            out.append(q);pos.append((i,i+1))
        i+=1
    return ''.join(out),pos

def restore(text,quote):
    if not isinstance(quote,str) or not quote.strip():return None
    if text.count(quote)==1:return quote
    h,idx=surface(text);n,_=surface(quote);n=n.strip()
    if not n:return None
    hits=list(re.finditer(re.escape(n),h))
    if len(hits)!=1:return None
    m=hits[0];a,b=idx[m.start()][0],idx[m.end()-1][1]
    # Reject partial word/numeric-token matches, not just duplicate quotes.
    if m.start() and h[m.start()-1].isalnum() and n[0].isalnum():return None
    if m.end()<len(h) and h[m.end()].isalnum() and n[-1].isalnum():return None
    return text[a:b]

def repair_envelope(summary,ext):
    ext=deepcopy(ext)
    if not isinstance(ext,dict):return ext
    for c in ext.get('claims',[]) if isinstance(ext.get('claims'),list) else []:
        if not isinstance(c,dict):continue
        q=restore(summary,c.get('quote'))
        if q is not None:
            c['quote']=q;n=restore(q,c.get('number_text'))
            if n is not None:c['number_text']=n
        cq=restore(summary,c.get('condition_quote'))
        if cq is not None:
            c['condition_quote']=cq
            # Restore condition spelling only if verbatim evidence exists.
            cc=restore(cq,c.get('condition'))
            if cc is not None:c['condition']=cc
    for k in ('links','focus'):
        for l in ext.get(k,[]) if isinstance(ext.get(k),list) else []:
            if not isinstance(l,dict):continue
            q=restore(summary,l.get('quote'))
            if q is not None:l['quote']=q
            if k=='focus' and q:
                a=restore(q,l.get('label'))
                if a is not None:l['label']=a
    return ext

# Case-sensitive SI symbols; aliases for ordinary words. No ambiguous prefix conversion.
PHYS={
 'ns':('time','1e-9'),'µs':('time','1e-6'),'μs':('time','1e-6'),'us':('time','1e-6'),'ms':('time','1e-3'),'s':('time','1'),'min':('time','60'),'h':('time','3600'),'d':('time','86400'),'week':('time','604800'),
 'nm':('length','1e-9'),'µm':('length','1e-6'),'μm':('length','1e-6'),'mm':('length','1e-3'),'cm':('length','.01'),'m':('length','1'),'km':('length','1000'),
 'mm^2':('area','1e-6'),'cm^2':('area','1e-4'),'m^2':('area','1'),'km^2':('area','1e6'),
 'eV':('electron_energy','1'),'meV':('electron_energy','1e-3'),'keV':('electron_energy','1e3'),'MeV':('electron_energy','1e6'),
 'J':('energy','1'),'mJ':('energy','1e-3'),'µJ':('energy','1e-6'),'μJ':('energy','1e-6'),'nJ':('energy','1e-9'),'pJ':('energy','1e-12'),'fJ':('energy','1e-15'),
 'W':('power','1'),'mW':('power','1e-3'),'µW':('power','1e-6'),'μW':('power','1e-6'),'kW':('power','1000'),
 'Hz':('frequency','1'),'kHz':('frequency','1e3'),'MHz':('frequency','1e6'),'GHz':('frequency','1e9'),
 'g':('mass','1e-3'),'kg':('mass','1'),'mg':('mass','1e-6'),
 'b/s':('bitrate','1'),'kb/s':('bitrate','1e3'),'Mb/s':('bitrate','1e6'),'Gb/s':('bitrate','1e9'),
 'FLOP/s':('throughput','1'),'MFLOP/s':('throughput','1e6'),'GFLOP/s':('throughput','1e9'),'TFLOP/s':('throughput','1e12'),
 'FLOP/s/W':('efficiency','1'),'GFLOP/s/W':('efficiency','1e9')}
ALIAS={'hr':'h','hrs':'h','hour':'h','hours':'h','day':'d','days':'d','weeks':'week','wk':'week','wks':'week','nanosecond':'ns','nanoseconds':'ns','microsecond':'µs','microseconds':'µs','kilometer':'km','kilometers':'km','kilometre':'km','kilometres':'km','watt':'W','watts':'W','joule':'J','joules':'J','Mbps':'Mb/s','Gbps':'Gb/s','kbps':'kb/s','GF/s':'GFLOP/s','MF/s':'MFLOP/s','TF/s':'TFLOP/s','GF/s/Watt':'GFLOP/s/W','GF/s/W':'GFLOP/s/W','percent':'%','percentage':'%'}
COUNT_NOUNS={'article','concept','identified concept','generic concept','transistor','keyphrase','token','node','edge','graph','instance','resource','case','observation','user','sample','parameter','layer','dimension','bit','vertex','document','word','sentence','participant','subject','record','image','feature','class','item','turn','adu','trial','event','patient','query','operation'}
@lru_cache(maxsize=32768)
def stemwords(s):
    s=re.sub(r'([a-z])([A-Z])',r'\1 \2',surface(s)[0]);s=s.casefold().replace('vertices','vertex')
    return ' '.join(re.sub(r's$','',w) if len(w)>3 else w for w in re.findall(r'[a-z]+',s))
def count_compatible3(u,*labels):
    noun=u.removeprefix('count:'); needle=stemwords(noun)
    return any(re.search(r'\b'+re.escape(needle)+r'\b',stemwords(l)) for l in labels if l)
@lru_cache(maxsize=8192)
def unit3(u):
    s=str(u).strip().replace('²','^2').replace('³','^3');s=surface(s)[0].strip();s=s.replace('µ','μ').replace(' / ','/');s=re.sub(r'\s*/\s*','/',s)
    if s in PHYS or s in ('MB','GB','KB'):return s
    if s in ALIAS:return ALIAS[s]
    if s.casefold() in ALIAS and s.casefold() not in ('mbps','gbps','kbps','gf/s','mf/s','tf/s'):return ALIAS[s.casefold()]
    for noun in COUNT_NOUNS:
        if stemwords(s)==stemwords(noun):return 'count:'+noun
    # Avoid conflating SI symbol case; retain old non-SI units and prose aliases.
    if s in ('M','K','mEv','MEV','mw','MW','mb','gb','kb'):return None
    return UNIT2.get(s.casefold()) if s.casefold() not in {'hz','khz','mhz','mb','gb','kb'} else None

OLD_N=n2; OLD_H=h2; OLD_CAP=cap_unit; OLD_NORM=normlabel2; OLD_LOCAL=local_maps2; OLD_MAPS=maps2; OLD_COUNT=count_schema

def n2(s,decimal_comma=False,allow_count=False):
    s=str(s).replace('²','^2').replace('³','^3');s=surface(NAT['numeric_clean'](s))[0].strip();s=re.sub(r'\\(?:times|cdot)\s*','×',s);s=re.sub(r'\s*[×x]\s*10\s*\^?\s*([+-]?\d+)',r'e\1',s)
    m=re.fullmatch(r'('+NUM2+r')\s*(.*)',s)
    if not m:return None
    value,rest=m.groups();rest=rest.strip();base=OLD_N(value,decimal_comma,False)
    if not base:return None
    if not rest:return base
    u=unit3(rest)
    if u:return base[0],u
    if allow_count and re.fullmatch(r'(?:M|K|million|thousand|billion)(?:\s+(?:observations|instances|cases|users))?',rest):return OLD_N(value+' '+rest,decimal_comma,True)
    return None

def h2(s):
    s=str(s).replace('²','^2').replace('³','^3');s=surface(s)[0].strip();s=s.replace(r'\si', '').replace(r'\percent','%')
    m=re.search(r'[\[(]\s*([^\[\]()]+)\s*[\])]\s*$',s)
    if m:
        u=unit3(m[1]);
        if u and not u.startswith('count:'):return u
    if re.match(r'^\s*%\s*\w',s):return '%'
    return OLD_H(s)

def cap_unit(cap):
    # Only whole-table declarations. Never infer % by magnitude or metric name alone.
    s=surface(str(cap))[0].replace(r'\percent','%');u=OLD_CAP(s)
    if u:return u
    hits=[]
    for m in re.finditer(r'\b(?:all\s+)?(?:values|measurements|results|scores|energies)\s+(?:are\s+|reported\s+|expressed\s+)?in\s+\[?([A-Za-zµμ%/]+)\]?\b|\b(?:classification|recognition|prediction|test|training|overall)\s+accuracy\s*\(\s*(%)\s*\)',s,re.I):
        a=unit3(m[1] or m[2]);
        if a:hits.append(a)
    return hits[0] if hits and len(set(hits))==1 else None if hits else ''

@lru_cache(maxsize=32768)
def count_schema(*labels):return OLD_COUNT(*labels) or any(count_compatible3('count:'+n,*labels) for n in COUNT_NOUNS)

def schema2(x):return schema2_cached(dump(x['table']),x.get('caption',''))
# Reuse the V2 schema algorithm with V3 normalization functions and new isolated cache.
schema2_cached=lru_cache(maxsize=512)(schema2_cached.__wrapped__)

@lru_cache(maxsize=32768)
def normlabel2(s):
    s=str(s or '');t=surface(s)[0];t=re.sub(r'\\cite\w*\s*[^\s,;]+','',t)
    return OLD_NORM(t)

def label_candidates(s,items):
    a=normlabel2(s)
    if not a:return []
    exact=[i for i,b in items if normlabel2(b)==a]
    if exact:return exact
    # Restrict extension to non-semantic wrappers; no fuzzy matching or value comparisons.
    generic=r'\b(?:the|dataset|network|method|model|measure|metric|result|value|score)\b'
    def trim(t):return re.sub(r'\s+',' ',re.sub(generic,' ',t)).strip()
    aa=trim(a);found=[i for i,b in items if aa and aa==trim(normlabel2(b))]
    return found if len(found)==1 else []

def claimnum2(c,fs=None,m=None):
    n=n2(c['number_text'],allow_count=count_schema(c.get('entity',''),c.get('metric','')))
    if n:return n
    # Metric descriptor suffix may be removed only if the words are present in the extracted metric.
    s=surface(c['number_text'])[0].strip();q=re.fullmatch(r'('+NUM2+r')\s*(%)?\s+([A-Za-z][A-Za-z -]*)',s)
    if q and q[3] and not re.search(r'\b(?:increase|decrease|reduction|improvement|difference|higher|lower|to|and|or|range)\b',q[3],re.I):
        if count_compatible3('count:'+q[3],c.get('metric','')):
            base=n2(q[1]);return (base[0],q[2] or 'count:'+q[3].casefold()) if base else None
    return None

def align2(c,m,fs,units):
    if not m:return None,'unresolved semantic grounding'
    n=claimnum2(c,fs,m);ij=m['row'],m['col'];matches=[f for f in fs if f[:2]==ij]
    if not n:return None,'unparseable or non-scalar numeric expression'
    if len(matches)!=1:return None,'unresolved source cell'
    src=matches[0];hu=src[3];u=n[1] or hu
    if u.startswith('count:') and not hu:
        meta=fs[src]
        if count_compatible3(u,meta['row_label'],meta['column_label']):u=''
        else:return None,'count descriptor not established by source labels'
    if u!=hu:
        if u in PHYS and hu in PHYS and PHYS[u][0]==PHYS[hu][0]:return (*ij,valstr(Decimal(n[0])*Decimal(PHYS[u][1])/Decimal(PHYS[hu][1])),hu),'explicit same-dimension conversion'
        return None,'explicit unit mismatch or unspecified source unit'
    return (*ij,n[0],u),'aligned'

def filter2(c,q,f,fs):
    n=claimnum2(c)
    if not n or not n[1].startswith('count:'):return True
    if q and q[3]:return f[3]==q[3]
    return count_compatible3(n[1],fs[f]['row_label'],fs[f]['column_label'])

# V2 natural2 remains verbatim, with only the front-end function namespace replaced.
# If a count descriptor is validated against a unitless cell, do not impose a fictitious explicit unit on candidate search.
# This is accomplished by passing the original cell unit to the frozen engine, not changing its scoring rules.
OLD_FOCUS=clean_focus2
def clean_focus2(summary,ext):return OLD_FOCUS(summary,repair_envelope(summary,ext))
# Restore condition evidence when an exact normalized condition is in the SAME unique sentence.
# This is not an inference of missing conditions; the claim's stated condition must be literally present.
_REPAIR_ENV=repair_envelope
def repair_envelope(summary,ext):
    ext=_REPAIR_ENV(summary,ext)
    if not isinstance(ext,dict):return ext
    for c in ext.get('claims',[]) if isinstance(ext.get('claims'),list) else []:
        if not isinstance(c,dict):continue
        q=c.get('quote','');cond=c.get('condition','');cq=c.get('condition_quote','')
        if not isinstance(q,str) or not isinstance(cond,str) or not cond:continue
        sp=NAT['quote_span'](summary,q)
        if not sp:continue
        oldok=isinstance(cq,str) and NAT['quote_span'](summary,cq) and NAT['ordered_tokens'](NAT['condition_tokens'](cond),NAT['condition_tokens'](cq))
        if oldok:continue
        sentence=next((s for a,b,s in sentence_spans(summary) if a<=sp[0] and sp[1]<=b),None)
        if not sentence or summary.count(sentence)!=1:continue
        found=restore(sentence,cond)
        if found is not None and NAT['ordered_tokens'](NAT['condition_tokens'](found),NAT['condition_tokens'](sentence)):
            c['condition']=found;c['condition_quote']=sentence
    return ext
# Reject a partial numerical token (e.g. extracted 92 from 92.5). Exact source text is necessary, not sufficient.
_ENV2=repair_envelope
def repair_envelope(summary,ext):
    ext=_ENV2(summary,ext)
    if not isinstance(ext,dict):return ext
    for c in ext.get('claims',[]) if isinstance(ext.get('claims'),list) else []:
        if not isinstance(c,dict) or c.get('kind')!='direct':continue
        q=c.get('quote','');n=c.get('number_text','')
        if not isinstance(q,str) or not isinstance(n,str) or not n:continue
        # If number_text is itself a bare numeric literal, require a complete literal in original prose.
        if re.fullmatch(NUM2,n.strip()):
            sp=NAT['quote_span'](summary,q);matches=list(re.finditer(r'(?<![\w.,])'+re.escape(n.strip())+r'(?![\w]|[.,]\d)',q))
            # Decimal punctuation after the value may terminate a sentence; only a following digit makes it partial.
            if not matches or not sp:c['number_text']='';continue
            if not any(not re.search(r'[\w.,]$',summary[:sp[0]+m.start()]) and not re.match(r'[\w]|[.,]\d',summary[sp[0]+m.end():]) for m in matches):c['number_text']=''
    return ext
