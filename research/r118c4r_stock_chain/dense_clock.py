"""Denser uniform cost bracket without repeating the transported defect selector."""
from pathlib import Path
import numpy as np,json,time,hashlib
D=Path(__file__).resolve().parent;P=D.parent;K=P/'r118c4m_coupled_stage';L=P/'r118c4l_implicit_branch'
src=(K/'clock.py').read_text();ns={'__file__':str(K/'clock.py'),'__name__':'prior'};exec(compile(src[:src.index('rows=[];arr={};comparisons=[]')],str(K/'clock.py'),'exec'),ns)
grid,run,pp,obs=[ns[k] for k in ['grid','run','pp','obs']]
data=np.load(L/'HELDOUT_GOAL.npz');old=json.loads((D/'CLOCK.json').read_text());rows=[];comparisons=[];arr={}
for case,ss,kk in [('low_shear_high_opacity',.5,1.25),('high_shear_low_opacity',2.,.75)]:
 ref=data[case+'_ref'];floor=np.maximum([np.linalg.norm(x) for x in obs(ref)],1e-32)
 def err(y):return np.array([float(np.linalg.norm(a-b)/s) for a,b,s in zip(obs(y),obs(ref),floor)])
 ad=next(x['adaptive'] for x in old['comparisons'] if x['adaptive']['case']==case)
 for k in [6144,7168,8192]:
  t=grid(k);secs=[];ys=[]
  for j in range(3):
   y,sec=run(t,pp[0],ss,kk);secs.append(sec);ys.append(y)
  assert all(np.array_equal(y,ys[0]) for y in ys)
  r=dict(case=case,method='uniform',steps=len(t)-1,median_seconds=float(np.median(secs)),total_seconds=secs,error=err(y).tolist(),norm=float(np.linalg.norm(err(y))));rows.append(r);arr[case+'_'+str(k)]=y;print(json.dumps(r),flush=True)
 cand=[r for r in rows+old['rows'] if r['case']==case and r['method']=='uniform' and r['median_seconds']<=ad['median_seconds']]
 best=min(cand,key=lambda x:x['norm']) if cand else None
 comparisons.append(dict(adaptive=ad,best_uniform_at_or_below_cost=best,error_ratio=ad['norm']/best['norm'] if best else None))
np.savez_compressed(D/'DENSE_CLOCK.npz',**arr)
(D/'DENSE_CLOCK.json').write_text(json.dumps(dict(rows=rows,comparisons=comparisons,prior_sha=hashlib.sha256((D/'CLOCK.json').read_bytes()).hexdigest(),source_sha=hashlib.sha256((L/'HELDOUT_GOAL.npz').read_bytes()).hexdigest(),scope='additional uniform cost bracket, three repeats on same host but not interleaved with prior adaptive runs; finite reference and timing variability retained'),indent=2,allow_nan=False)+'\n')
print(json.dumps(comparisons,indent=2))
