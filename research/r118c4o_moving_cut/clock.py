"""Cheap coefficient variation clock selection, actual CF4 on heldout snapshots."""
from pathlib import Path
import numpy as np,json,time,hashlib
D=Path(__file__).resolve().parent;P=D.parent;K=P/'r118c4m_coupled_stage';L=P/'r118c4l_implicit_branch'
src=(K/'clock.py').read_text();ns={'__file__':str(K/'clock.py'),'__name__':'prior'}
tm=time.monotonic();exec(compile(src[:src.index('rows=[];arr={};comparisons=[]')],str(K/'clock.py'),'exec'),ns);setup=time.monotonic()-tm
grid,refine,run,pp,f,obs=[ns[k] for k in ['grid','refine','run','pp','f','obs']]
data=np.load(L/'HELDOUT_GOAL.npz');rows=[];arrays={};comparisons=[]
for case,ss,kk in [('low_shear_high_opacity',.5,1.25),('high_shear_low_opacity',2.,.75)]:
 ref=data[case+'_ref'];ref2=data[case+'_ref8192'];floor=np.maximum([np.linalg.norm(x) for x in obs(ref)],1e-32)
 def err(y):return np.array([float(np.linalg.norm(a-b)/s) for a,b,s in zip(obs(y),obs(ref),floor)])
 def test(method,t,sel=0):
  y,sec=run(t,pp[0],ss,kk);r=dict(case=case,method=method,dim=len(pp[0]),steps=len(t)-1,selection_seconds=sel,integrate_seconds=sec,total_seconds=sel+sec,error=err(y).tolist(),norm=float(np.linalg.norm(err(y))),ref_gap=err(ref2).tolist());rows.append(r);arrays[f'{case}_{method}_{len(t)-1}']=y;print(r,flush=True);return r
 t=grid(128);tm=time.monotonic();scale=np.array([ss]*5+[kk]);a=np.array([f(x) for x in t])*scale;mid=np.array([f(x) for x in (t[:-1]+t[1:])/2])*scale;dt=np.diff(t)
 score=dt**4*np.linalg.norm(np.diff(a,axis=0),axis=1)*(1+np.linalg.norm(mid,axis=1))**3
 t2=refine(t,np.argsort(-score,kind='stable')[:64]);sel=time.monotonic()-tm
 adaptive=test('coefficient_variation',t2,sel)
 uni=[test('uniform',grid(k)) for k in [128,192,256,512]]
 eligible=[r for r in uni if r['total_seconds']<=adaptive['total_seconds']]
 comparisons.append(dict(adaptive=adaptive,best_uniform_at_or_below_cost=min(eligible,key=lambda r:r['norm']) if eligible else None))
np.savez_compressed(D/'CLOCK.npz',**arrays)
(D/'CLOCK.json').write_text(json.dumps(dict(rows=rows,comparisons=comparisons,setup_seconds=setup,source_sha=hashlib.sha256((L/'HELDOUT_GOAL.npz').read_bytes()).hexdigest(),scope='Coefficient variation heuristic without adjoint or defect propagation, actual 48-dimensional CF4; one timing per candidate; finite reference and two previous heldout scenarios.'),indent=2,allow_nan=False)+'\n')
