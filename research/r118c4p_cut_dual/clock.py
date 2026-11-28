"""Measured cheap commutator norm clock proxy, identical previous heldout CF4 references."""
from pathlib import Path
import numpy as np,json,time,hashlib
D=Path(__file__).resolve().parent;P=D.parent;K=P/'r118c4m_coupled_stage';L=P/'r118c4l_implicit_branch'
src=(K/'clock.py').read_text();ns={'__file__':str(K/'clock.py'),'__name__':'prior'};exec(compile(src[:src.index('rows=[];arr={};comparisons=[]')],str(K/'clock.py'),'exec'),ns)
grid,refine,run,pp,f,obs,ops,C=[ns[k] for k in ['grid','refine','run','pp','f','obs','ops','C']]
data=np.load(L/'HELDOUT_GOAL.npz');rows=[];arrays={};comparisons=[]
for case,ss,kk in [('low_shear_high_opacity',.5,1.25),('high_shear_low_opacity',2.,.75)]:
 ref=data[case+'_ref'];ref2=data[case+'_ref8192'];floor=np.maximum([np.linalg.norm(x) for x in obs(ref)],1e-32)
 def err(y):return np.array([float(np.linalg.norm(a-b)/s) for a,b,s in zip(obs(y),obs(ref),floor)])
 def test(method,t,sel=0):
  y,sec=run(t,pp[0],ss,kk);r=dict(case=case,method=method,steps=len(t)-1,selection_seconds=sel,total_seconds=sel+sec,error=err(y).tolist(),norm=float(np.linalg.norm(err(y))),ref_gap=err(ref2).tolist());rows.append(r);arrays[f'{case}_{method}_{len(t)-1}']=y;print(json.dumps(r),flush=True);return r
 t=grid(128);tm=time.monotonic();p=pp[0];q=np.array([A[p][:,p].toarray() for A in [*ops,C]]);pairs=[(i,j) for i in range(6) for j in range(i+1,6)];comm=np.array([(q[i]@q[j]-q[j]@q[i]).ravel() for i,j in pairs]);gram=(comm.conj()@comm.T).real
 scale=np.array([ss]*5+[kk]);a=np.array([f(x) for x in t])*scale;mid=np.array([f(x) for x in (t[:-1]+t[1:])/2])*scale;dt=np.diff(t);prime=np.diff(a,axis=0)/dt[:,None]
 v=np.stack([mid[:,i]*prime[:,j]-mid[:,j]*prime[:,i] for i,j in pairs],axis=1)
 cn=np.sqrt(np.maximum(np.einsum('ni,ij,nj->n',v,gram,v),0));an=np.linalg.norm(mid@q.reshape(6,-1),axis=1)
 score=dt**5*cn*(1+an)**2;t2=refine(t,np.argsort(-score,kind='stable')[:64]);sel=time.monotonic()-tm
 ad=test('commutator',t2,sel);uni=[test('uniform',grid(k)) for k in [128,192,256,512]];eligible=[r for r in uni if r['total_seconds']<=ad['total_seconds']]
 comparisons.append(dict(adaptive=ad,best_uniform_at_or_below_cost=min(eligible,key=lambda r:r['norm']) if eligible else None,commutator_nonzero=int(np.count_nonzero(cn)),gram_rank=int(np.linalg.matrix_rank(gram))))
np.savez_compressed(D/'CLOCK.npz',**arrays)
(D/'CLOCK.json').write_text(json.dumps(dict(rows=rows,comparisons=comparisons,source_sha=hashlib.sha256((L/'HELDOUT_GOAL.npz').read_bytes()).hexdigest(),scope='commutator Frobenius proxy heuristic, not asymptotic goal defect; one wall timing, 48-dimensional retained hierarchy and two heldout clocks'),indent=2,allow_nan=False)+'\n')
