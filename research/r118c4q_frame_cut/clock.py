"""State-projected commutator action as a cheap score during actual CF4 coarse pass."""
from pathlib import Path
import numpy as np,json,time,hashlib
D=Path(__file__).resolve().parent;P=D.parent;K=P/'r118c4m_coupled_stage';L=P/'r118c4l_implicit_branch'
src=(K/'clock.py').read_text();ns={'__file__':str(K/'clock.py'),'__name__':'prior'};exec(compile(src[:src.index('rows=[];arr={};comparisons=[]')],str(K/'clock.py'),'exec'),ns)
grid,refine,run,pp,f,obs,initial,O,N,cd,ex,native_ops,a1,a2,z1,z2=[ns[k] for k in ['grid','refine','run','pp','f','obs','initial','O','N','cd','ex','native_ops','a1','a2','z1','z2']]
data=np.load(L/'HELDOUT_GOAL.npz');rows=[];arrays={};comparisons=[]
for case,ss,kk in [('low_shear_high_opacity',.5,1.25),('high_shear_low_opacity',2.,.75)]:
 ref=data[case+'_ref'];ref2=data[case+'_ref8192'];floor=np.maximum([np.linalg.norm(x) for x in obs(ref)],1e-32)
 def err(y):return np.array([float(np.linalg.norm(a-b)/s) for a,b,s in zip(obs(y),obs(ref),floor)])
 def test(method,t,sel=0):
  y,sec=run(t,pp[0],ss,kk);r=dict(case=case,method=method,steps=len(t)-1,selection_seconds=sel,total_seconds=sel+sec,error=err(y).tolist(),norm=float(np.linalg.norm(err(y))),ref_gap=err(ref2).tolist());rows.append(r);arrays[f'{case}_{method}_{len(t)-1}']=y;print(json.dumps(r),flush=True);return r
 t=grid(128);tm=time.monotonic();p=pp[0];q=native_ops(p);y=initial[p].copy();scores=[];dt=np.diff(t)
 def mat(t):
  v=f(t);return (sum(ss*x*A for x,A in zip(v[:5],q[:5]))+kk*v[5]*q[5]).tocsr()
 for l,r in zip(t[:-1],t[1:]):
  h=r-l;A,B=mat(l+z1*h),mat(l+z2*h);scores.append(h**4*(O[:,p]@(A@(B@y)-B@(A@y))))
  y=ex(h*(a1*A+a2*B),ex(h*(a2*A+a1*B),y))
 out=np.zeros(N,cd);out[p]=y;scale=np.repeat(np.maximum([np.linalg.norm(x) for x in obs(out)],1e-32),[5,7,9]);score=np.linalg.norm(np.array(scores)/scale[None,:],axis=1)
 t2=refine(t,np.argsort(-score,kind='stable')[:64]);sel=time.monotonic()-tm
 ad=test('projected_commutator_action',t2,sel);uni=[test('uniform',grid(k)) for k in [128,192,256,512,768,1024]];eligible=[r for r in uni if r['total_seconds']<=ad['total_seconds']]
 comparisons.append(dict(adaptive=ad,best_uniform_at_or_below_cost=min(eligible,key=lambda r:r['norm']) if eligible else None))
np.savez_compressed(D/'CLOCK.npz',**arrays)
(D/'CLOCK.json').write_text(json.dumps(dict(rows=rows,comparisons=comparisons,source_sha=hashlib.sha256((L/'HELDOUT_GOAL.npz').read_bytes()).hexdigest(),scope='state and observable projected commutator action during CF4 coarse pass, heuristic not full transported goal defect; actual measured costs and prior finite reference'),indent=2,allow_nan=False)+'\n')
