"""Direct transported CF4 local defect identity and matched wall-cost repeated tests."""
from pathlib import Path
import numpy as np,json,time,hashlib
D=Path(__file__).resolve().parent;P=D.parent;K=P/'r118c4m_coupled_stage';L=P/'r118c4l_implicit_branch'
src=(K/'clock.py').read_text();ns={'__file__':str(K/'clock.py'),'__name__':'prior'};exec(compile(src[:src.index('rows=[];arr={};comparisons=[]')],str(K/'clock.py'),'exec'),ns)
grid,refine,run,pp,f,obs,initial,O,N,cd,ex,native_ops,a1,a2,z1,z2,choose=[ns[k] for k in ['grid','refine','run','pp','f','obs','initial','O','N','cd','ex','native_ops','a1','a2','z1','z2','choose']]
data=np.load(L/'HELDOUT_GOAL.npz');rows=[];arrays={};comparisons=[]
for case,ss,kk in [('low_shear_high_opacity',.5,1.25),('high_shear_low_opacity',2.,.75)]:
 ref=data[case+'_ref'];ref2=data[case+'_ref8192'];floor=np.maximum([np.linalg.norm(x) for x in obs(ref)],1e-32);scale=np.repeat(floor,[5,7,9]);p=pp[0];q=native_ops(p);OO=O[:,p]
 def err(y):return np.array([float(np.linalg.norm(a-b)/s) for a,b,s in zip(obs(y),obs(ref),floor)])
 def mat(t):
  v=f(t);return (sum(ss*x*A for x,A in zip(v[:5],q[:5]))+kk*v[5]*q[5]).tocsr()
 def mats(l,r):
  h=r-l;A,B=mat(l+z1*h),mat(l+z2*h);return h*(a2*A+a1*B),h*(a1*A+a2*B)
 def step(ab,y):return ex(ab[1],ex(ab[0],y))
 def adj(ab,y):return ex(ab[0].conj().T.tocsr(),ex(ab[1].conj().T.tocsr(),y))
 def defect(t):
  yc=initial[p].copy();yf=yc.copy();dd=[];ff=[]
  for l,r in zip(t[:-1],t[1:]):
   m=(l+r)/2;F1,F2=mats(l,m),mats(m,r);co=step(mats(l,r),yc);fi=step(F2,step(F1,yc))
   dd.append(fi-co);ff.append((F1,F2));yc=co;yf=step(F2,step(F1,yf))
  W=OO.conj().T;Q=[]
  for z,(F1,F2) in zip(reversed(dd),reversed(ff)):
   Q.append(W.conj().T@z);W=adj(F1,adj(F2,W))
  Q=np.array(Q[::-1])/scale[None,:];identity=float(np.linalg.norm(Q.sum(0)-OO@(yf-yc)/scale));assert identity<1e-11
  return Q,identity
 def test(method,t):
  secs=[];sels=[];last=None;gap=None
  for rep in range(3):
   tm=time.monotonic()
   if method=='signed':
    Q,gap=defect(t);t2=refine(t,choose(Q,64,'signed',t));sel=time.monotonic()-tm
   else:t2=t;sel=0.
   y,sec=run(t2,p,ss,kk);secs.append(sec+sel);sels.append(sel);last=y
  r=dict(case=case,method=method,steps=len(t2)-1,total_seconds=secs,median_seconds=float(np.median(secs)),selection_seconds=sels,error=err(last).tolist(),norm=float(np.linalg.norm(err(last))),defect_identity=gap,ref_gap=err(ref2).tolist());rows.append(r);arrays[f'{case}_{method}_{len(t2)-1}']=last;print(json.dumps(r),flush=True);return r
 ad=test('signed',grid(128));uni=[test('uniform',grid(k)) for k in [192,512,1024,2048,4096]];eligible=[r for r in uni if r['median_seconds']<=ad['median_seconds']]
 comparisons.append(dict(adaptive=ad,best_uniform_at_or_below_cost=min(eligible,key=lambda r:r['norm']) if eligible else None))
np.savez_compressed(D/'CLOCK.npz',**arrays)
(D/'CLOCK.json').write_text(json.dumps(dict(rows=rows,comparisons=comparisons,source_sha=hashlib.sha256((L/'HELDOUT_GOAL.npz').read_bytes()).hexdigest(),scope='actual 48-dimensional CF4, exact telescoping fine-transport local defect identity, 3 timing repeats, two heldout clocks; includes selection and final integration; no generic optimality claim'),indent=2,allow_nan=False)+'\n')
