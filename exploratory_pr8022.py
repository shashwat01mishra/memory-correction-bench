import json,sys
sys.path.insert(0,'.')
from datetime import datetime,timezone
import numpy as np
from mcb.analyze import load,best_rank,boot_mean
from mcb.arms import ARMS
rows=[r for r in load('results/raw/lme.jsonl.gz') if r['kind']=='KU']
lab={q['qid']:q['label'] for q in json.load(open('results/ku_labels.json'))['questions']} if 'label' in json.load(open('results/ku_labels.json'))['questions'][0] else None
if lab is None:
    print(json.load(open('results/ku_labels.json'))['questions'][0]); sys.exit()
D=datetime.fromisoformat
def disc(pool,now,w,tau):
    def f(p):
        age=max(0,(now-D(p['created_at'])).total_seconds()/86400)
        return p['mem0_score']*(1-w*(1-1/(1+age/tau)))
    return [(p['id'],[p['id']]) for p in sorted(pool,key=f,reverse=True)]
def met(order,r):
    # evidence by calendar day: newest day = new
    days=sorted({e['date'][:10] for e in r['evidence']})
    new=[e['id'] for e in r['evidence'] if e['date'][:10]==days[-1]]
    old=[e['id'] for e in r['evidence'] if e['date'][:10]!=days[-1]]
    bn,bo=best_rank(order,new),best_rank(order,old)
    return dict(stale=float(bo<bn),top1=float(bn==0),new5=float(bn<5),old5=float(bo<5))
def report(name,fn):
    m={r['qid']:met(fn(r),r) for r in rows}
    C=[q for q in m if lab[q]=='CURRENT'];P=[q for q in m if lab[q]=='PAST']
    s=boot_mean([m[q]['stale'] for q in C])
    print(f"{name:34s} stale {100*s[0]:.1f} [{100*s[1]:.1f},{100*s[2]:.1f}] ({int(sum(m[q]['stale'] for q in C))}/{len(C)}) top1 {100*np.mean([m[q]['top1'] for q in C]):.1f} new5 {100*np.mean([m[q]['new5'] for q in C]):.1f} | PAST old5 {int(sum(m[q]['old5'] for q in P))}/{len(P)}")
report('Mem0',lambda r:ARMS['A1_mem0'](r['pool']))
report('rank recency .3',lambda r:ARMS['A3_recency_0.3'](r['pool']))
latest=lambda r:max(D(p['created_at']) for p in r['pool'])
today=datetime(2026,12,23,tzinfo=timezone.utc)
for w in (.25,.4):
  for tau in (365,90,30):
    report(f'#8022 w={w} tau={tau} now=newest mem',lambda r:disc(r['pool'],latest(r),w,tau))
    report(f'#8022 w={w} tau={tau} now=2026-12-23',lambda r:disc(r['pool'],today,w,tau))
gaps=[(max(D(e['date']) for e in r['evidence'])-min(D(e['date']) for e in r['evidence'])).days for r in rows if lab[r['qid']]=='CURRENT']
print('gap days old->new',np.percentile(gaps,[0,25,50,75,100]))
print('pool span',np.median([(latest(r)-min(D(p['created_at']) for p in r['pool'])).days for r in rows]))
print('--- age curve w=.25 tau=365')
from datetime import timedelta
C=[r for r in rows if lab[r['qid']]=='CURRENT']
base=np.array([met(ARMS['A1_mem0'](r['pool']),r)['stale'] for r in C])
for d in (0,30,90,180,365,730,1095):
    x=np.array([met(disc(r['pool'],latest(r)+timedelta(days=d),.25,365),r)['stale'] for r in C])
    a=boot_mean(x);b=boot_mean(x-base)
    print(d,int(x.sum()),[round(100*v,1) for v in a],'diff',[round(100*v,1) for v in b],'fixed',int(((base==1)&(x==0)).sum()),'broken',int(((base==0)&(x==1)).sum()))
