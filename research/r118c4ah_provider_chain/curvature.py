"""Actual fixed-node mean curvature; independent MP80 root/finite difference."""
from pathlib import Path
import numpy as np,json,hashlib,importlib.util,mpmath as mp,math
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4af_adaptive_tilt';S=D.parent/'r118c4ag_spectral_jvp/capture_NATIVE.log'
spec=importlib.util.spec_from_file_location('paired',Y/'paired_tilt.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.ab.S=S;mp.mp.dps=80
mf=m.mf
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 cases,_=m.ab.read();base={}
 for line in S.open():
  a=line.strip().split(',')
  if a[0]=='C4AF_NODE':base.setdefault((int(a[1]),int(a[2]),float(a[3])),[]).append((int(a[4]),np.array(a[5:],float)))
 assert len(base)==36;rows=[];arr={}
 for key,nodes in sorted(base.items()):
  z=np.stack([v for _,v in sorted(nodes)]);q=z[:,0];a=np.c_[q,z[:,1],z[:,3:9]];w=a[:,1];N=math.fsum(w);p=w/N;v=(q-q.min())/(q.max()-q.min());mu=math.fsum(p*v);t=v-mu;V=math.fsum(p*t*t);k3=math.fsum(p*t*t*t);assert V>0
  dd=w*((t*t-V)/V**2-t*k3/V**3)
  number=abs(math.fsum(dd))/math.fsum(abs(dd));moment=abs(math.fsum(v*dd))/max(math.fsum(abs(v*dd)),1e-300)
  kernels=[];case=cases[key[0],0,0.]
  for node in a:
   vals=list(map(mf,node));vals[1]=mp.mpf(1);kernels.append(m.ab.output(vals,case,True))
  K=np.array([[float(y) for y in row] for row in kernels]);out=np.array([math.fsum(dd*K[:,j]) for j in range(13)]);gross=np.array([math.fsum(abs(dd*K[:,j])) for j in range(13)])
  ladder=[]
  for fraction in [1e-3,1e-5]:
   h=mp.mpf(str(fraction))*min(mp.sqrt(mf(V)),mf(mu),1-mf(mu));dp,_,_=m.solve_mp(w,v,h,mp.mpf(0));dn,_,_=m.solve_mp(w,v,-h,mp.mpf(0));ref=[mp.fsum((a+b)*k[j] for a,b,k in zip(dp,dn,kernels))/(h*h) for j in range(13)]
   err=np.array([float(abs(mf(x)-r)) for x,r in zip(out,ref)])/np.maximum(gross,1e-300);ladder.append(dict(step=float(h),gross_error=float(max(err)),channel_gross=err.tolist(),reference=list(map(float,ref))))
  row=dict(key=list(key),nodes=len(w),descending=bool(q[-1]<q[0]),variance=V,third_central=k3,number_constraint=number,mean_constraint=moment,curvature=out.tolist(),gross=gross.tolist(),ladder=ladder)
  row['finite_pass']=bool(number<1e-11 and moment<1e-11 and ladder[-1]['gross_error']<1e-7);rows.append(row)
  arr[str(key)+'_ddw']=dd;arr[str(key)+'_curvature']=out;arr[str(key)+'_reference']=np.array(ladder[-1]['reference'])
  print(key,'V',V,'constraints',number,moment,'gross',[e['gross_error'] for e in ladder],flush=True)
 np.savez_compressed(D/'CURVATURE.npz',**arr);out=dict(rows=rows,all_finite_pass=all(r['finite_pass'] for r in rows),source_sha=sha(S),solver_sha=sha(Y/'paired_tilt.py'),script_sha=sha(Path(__file__)),mp_dps=80,scope='second derivative with respect to normalized mean; fixed source kernels, nodes and positive baseline weights')
 (D/'CURVATURE.json').write_text(json.dumps(out,indent=2)+'\n');print('SUMMARY',len(rows),out['all_finite_pass'])
if __name__=='__main__':main()
