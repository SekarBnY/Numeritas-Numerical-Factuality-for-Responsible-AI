"""Frozen C2 physical-cell decision engine. Source: V3 notebook cell 3."""
CFG={'w_context':.5,'min_score':.25,'margin':.5}
def choose_cell(q, fs, cues=(), anchors=(), cfg=CFG, allow_context=True, allow_cross=True, forced=False, explicit_unit=None, candidate_filter=None):
    if q is None:return dict(action='unassessed',cell=None,detected_error=None,reason='unresolved target grounding')
    if q in fs:return dict(action='preserve',cell=q,detected_error=False,reason='supported target; neighbors evaluated independently')
    # An implicit unit follows its source header if the corresponding axis changes.
    # Explicit units cannot silently change; no scale conversion is attempted.
    if explicit_unit is None:explicit_unit=q[3]
    opts=sorted(f for f in fs if sum(a!=b for a,b in zip(f[:3],q[:3]))==1 and (not explicit_unit or f[3]==explicit_unit) and (candidate_filter is None or candidate_filter(f)))
    if not opts:return dict(action='abstain',cell=None,detected_error=True,reason='no one-field source candidate',candidates=[])
    cu=list(cues) if allow_context else []; an=list(anchors) if allow_cross else []
    def anchor_ok(f,a):
        k,idx,val,unit=a[:4]; pos=[None,None];pos[k]=f[k];pos[1-k]=idx
        return any(h[:2]==tuple(pos) and h[2]==val and (not unit or h[3]==unit) for h in fs)
    ranked=[]
    for f in opts:
        cv=[1 if f[k]==idx else -1 for k,idx,*_ in cu];av=[1 if anchor_ok(f,a) else -1 for a in an]
        wc=cfg['w_context'] if cv else 0;wa=1-cfg['w_context'] if av else 0
        score=((wc*sum(cv)/len(cv) if cv else 0)+(wa*sum(av)/len(av) if av else 0))/(wc+wa) if wc+wa else 0
        ranked.append(dict(cell=f,score=score,conflict=(-1 in cv or -1 in av),context_votes=cv,cross_votes=av))
    ranked.sort(key=lambda r:(-r['score'],r['cell']));best=ranked[0];margin=best['score']-ranked[1]['score'] if len(ranked)>1 else None
    extra=dict(candidates=ranked,score=best['score'],margin=margin,context_cues=cu,cross_cues=an)
    if not forced and (best['conflict'] or (len(ranked)>1 and (best['score']<cfg['min_score'] or margin<cfg['margin']))):
        return dict(action='abstain',cell=None,detected_error=True,reason='contradictory evidence' if best['conflict'] else 'insufficient evidence or margin',**extra)
    return dict(action='repair',cell=best['cell'],detected_error=True,reason='one-field supported repair consistent with available evidence',**extra)

