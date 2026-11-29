"""Native Rust fixed-node tilt output versus independent MP70 reference."""
from pathlib import Path
import numpy as np,json,hashlib,importlib.util,mpmath as mp
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4af_adaptive_tilt';S=D/'capture_NATIVE.log'
sp=importlib.util.spec_from_file_location('paired',Y/'paired_tilt.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);m.ab.S=S;mp.mp.dps=70
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 cases,_=m.ab.read();base={};dw={};rows0={};refused=[]
 for l in S.open():
  a=l.strip().split(',');tag=a[0]
  if tag=='C4AF_NODE':
   key=(int(a[1]),int(a[2]),float(a[3]));base.setdefault(key,[]).append((int(a[4]),np.array(a[5:],float)))
  elif tag=='C4AG_TILT_NODE':
   key=(int(a[1]),int(a[2]),float(a[3]),float(a[4]));dw.setdefault(key,[]).append((int(a[5]),float(a[6])))
  elif tag=='C4AG_TILT':
   key=(int(a[1]),int(a[2]),float(a[3]),float(a[4]));rows0[key]=np.array(a[5:],float)
  elif tag=='C4AG_TILT_REFUSED':refused.append(a)
 assert len(base)==36 and len(rows0)==108 and not refused
 rows=[];arr={}
 for key,t in rows0.items():
  z=np.stack([v for _,v in sorted(base[key[:3]])]);q=z[:,0];a=np.c_[q,z[:,1],z[:,3:9]];v=(q-q.min())/(q.max()-q.min());w=a[:,1];d=np.array([x for _,x in sorted(dw[key])]);dm=key[3];assert len(d)==len(w)
  ref,lam,mu=m.solve_mp(w,v,m.mf(dm),mp.mpf(0));norm=mp.fsum(abs(x) for x in ref)
  err=float(mp.fsum(abs(m.mf(x)-y) for x,y in zip(d,ref))/max(norm,mp.mpf('1e-300')))
  # Exact source linear in weight at fixed q, sigma and excess.
  c=cases[key[0],0,0.];refnode=[]
  for x,r in zip(a,ref):
   vv=list(map(m.mf,x));vv[1]=r;refnode.append(m.ab.output(vv,c,True))
  total=m.ab.sum_mp(refnode);gross=np.array([float(mp.fsum(abs(x) for x in v)) for v in zip(*refnode)])
  st=m.ab.metric(t[3:16],total,gross);dr=m.ab.metric(t[16:29],total,gross)
  assert err<1e-10 and st['gross_relative']<1e-10
  row=dict(key=list(key),nodes=len(w),descending=bool(q[-1]<q[0]),weight_relative=err,stable_gross=st['gross_relative'],direct_gross=dr['gross_relative'],mean_shift=float(dm),root_residual=float(t[2]),number_gross=float(abs(np.sum(d))/max(np.sum(abs(d)),1e-300)));rows.append(row);tag=str(key);arr[tag+'_stable']=t[3:16];arr[tag+'_reference']=np.array(list(map(float,total)));arr[tag+'_direct']=t[16:29];arr[tag+'_weight']=d
 out=dict(rows=rows,refused=refused,source_sha=sha(S),prior_reference_sha=sha(Y/'paired_tilt.py'),scope='native fixed-coordinate pure weight tilt in actual common-grid diagnostic; not production Newton update, no geometry/source cross-section change in these increments')
 (D/'NATIVE_TILT.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');np.savez_compressed(D/'NATIVE_TILT.npz',**arr)
 print('native',len(rows),'descending',sum(r['descending'] for r in rows),'stable',max(r['stable_gross'] for r in rows),'weight',max(r['weight_relative'] for r in rows))
 for dm in [1e-12,1e-16]:
  r=[q for q in rows if q['mean_shift']==dm];print(dm,len(r),max(x['stable_gross'] for x in r),max(x['direct_gross'] for x in r))
if __name__=='__main__':main()
