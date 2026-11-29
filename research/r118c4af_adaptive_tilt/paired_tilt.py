"""Actual shared-node exponential tilt finite increments and 13-output source replay.
Use actual represented base weights; tiny target-mean shifts are controlled, not re-prepared."""
from pathlib import Path
import json,hashlib,math,importlib.util
import numpy as np,mpmath as mp
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ab_ax11_affine';S=D/'event_only_NATIVE.log'
sp=importlib.util.spec_from_file_location('ab',Y/'source_increment.py');ab=importlib.util.module_from_spec(sp);sp.loader.exec_module(ab);ab.S=S
mp.mp.dps=70
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def mf(x):return mp.mpf(float(x))
def solve_float(w,z,dm,dn):
 N=math.fsum(w);p=w/N;mu=math.fsum(p*z);v=z-mu
 var=math.fsum(p*v*v);assert var>0
 lam=dm/var
 for _ in range(24):
  a=np.expm1(lam*v);A=math.fsum(p*a);B=math.fsum(p*v*a);f=B/(1+A)-dm
  if abs(f)<=3e-15*max(abs(dm),1e-300):break
  p1=p*(1+a)/(1+A);der=math.fsum(p1*(v-dm)**2);lam-=f/der
 a=np.expm1(lam*v);A=math.fsum(p*a);d=w*(a-A)/(1+A)+dn*p*(1+a)/(1+A)
 # report centered moment, avoid subtracting reconstructed total energy.
 return d,float(lam),float(var),float(f)
def solve_mp(w,z,dm,dn):
 w=list(map(mf,w));z=list(map(mf,z));N=mp.fsum(w);p=[x/N for x in w];mu=mp.fsum(x*y for x,y in zip(p,z));v=[x-mu for x in z];var=mp.fsum(x*y*y for x,y in zip(p,v))
 if dm==0:lam=mp.mpf(0)
 else:
  def fun(t):
   a=[mp.expm1(t*x) for x in v];A=mp.fsum(x*y for x,y in zip(p,a));return mp.fsum(x*y*q for x,y,q in zip(p,v,a))/(1+A)-dm
  l=dm/var;lam=mp.findroot(fun,(l,l*(1+mp.mpf('.001'))),tol=mp.mpf('1e-62'),maxsteps=50)
  assert abs(fun(lam))<mp.mpf('1e-56')
 a=[mp.expm1(lam*x) for x in v];A=mp.fsum(x*y for x,y in zip(p,a));d=[q*(t-A)/(1+A)+dn*p0*(1+t)/(1+A) for q,p0,t in zip(w,p,a)]
 return d,lam,mu
def run_source(a,delta,c,reference):
 vals=[[mf(v)+q for v,q in zip(v0,d)] for v0,d in zip(a,reference)]
 base=[ab.output(v,c,True) for v in a];end=[ab.output(v,c,True) for v in vals];ref=[[y-x for x,y in zip(b,e)] for b,e in zip(base,end)]
 gross=np.array([float(mp.fsum(abs(x) for x in v)) for v in zip(*ref)]);total=ab.sum_mp(ref)
 stable=ab.sum_float([ab.diff(v,d,c) for v,d in zip(a,delta)])
 direct=ab.sum_float([ab.output(v,c) for v in a+delta])-ab.sum_float([ab.output(v,c) for v in a])
 return ab.metric(stable,total,gross),ab.metric(direct,total,gross),stable,np.array(list(map(float,total)))
def main():
 cases,nodes=ab.read();grid={};paired={};endpoints={}
 for l in S.open():
  v=l.strip().split(',')
  if v[0]=='C4AF_GRID':
   key=(int(v[1]),int(v[2]),float(v[3]));grid[key]=dict(fixed=v[4]=='true',same=v[5]=='true',panels=int(v[6]),counts=list(map(int,v[7:9])),moment=list(map(float,v[9:])))
  elif v[0]=='C4AF_NODE':
   key=(int(v[1]),int(v[2]),float(v[3]));paired.setdefault(key,[]).append((int(v[4]),np.array(v[5:],float)))
  elif v[0]=='C4AD_CUT':
   key=(int(v[1]),int(v[2]),float(v[3]));endpoints[key]=np.array(v[8:],float).reshape(4,13)
 assert len(grid)==40 and set(paired)=={k for k,v in grid.items() if v['same']}
 rows=[];controls=[];arr={};chosen=set()
 for key in sorted(paired):
  n=sorted(paired[key]);assert [i for i,_ in n]==list(range(grid[key]['counts'][0]));z=np.stack([v for _,v in n]);q=z[:,0];a=np.c_[q,z[:,1],z[:,3:9]];b=np.c_[q,z[:,2],z[:,9:15]];assert min(a[:,1])>0 and min(b[:,1])>0
  c=cases[key[0],0,0.];assert np.array_equal(c[2:8],cases[key][2:8])
  aa=ab.sum_float([ab.output(v,c) for v in a]);bb=ab.sum_float([ab.output(v,c) for v in b]);native=endpoints[key][:2];scale=np.maximum(abs(native),1e-300);parity=float(max(np.max(abs(aa-native[0])/scale[0]),np.max(abs(bb-native[1])/scale[1])));assert parity<2e-11
  d=b-a;ref=[[mf(y)-mf(x) for x,y in zip(v0,v1)] for v0,v1 in zip(a,b)];actual,ad,st,rr=run_source(a,d,c,ref)
  # Independent discrete exponential-family reconstruction on this actual common grid.
  zz=(q-q[0])/(q[-1]-q[0]);w=a[:,1];w1=b[:,1];N=mp.fsum(map(mf,w));N1=mp.fsum(map(mf,w1));dn=N1-N
  mu=mp.fsum(mf(x)*mf(y) for x,y in zip(zz,w))/N;mu1=mp.fsum(mf(x)*mf(y) for x,y in zip(zz,w1))/N1;dm=mu1-mu
  d0,lam,var,res=solve_float(w,zz,float(dm),float(dn));dr,lamr,mur=solve_mp(w,zz,dm,dn)
  er=float(mp.fsum(abs(mf(x)-y) for x,y in zip(d0,dr))/max(mp.fsum(abs(x) for x in dr),mp.mpf('1e-300')))
  enderr=float(mp.fsum(abs(mf(x)+y-mf(z)) for x,y,z in zip(w,dr,w1))/N1)
  assert er<1e-10 and enderr<1e-11,(key,er,enderr)
  ds=d.copy();ds[:,1]=d0;reference=[list(v) for v in ref]
  for v,r in zip(reference,dr):v[1]=r
  tilt,td,st0,rr0=run_source(a,ds,c,reference);assert max(actual['gross_relative'],tilt['gross_relative'])<1e-10
  row=dict(key=list(key),nodes=len(q),fixed=grid[key]['fixed'],primal_relative=parity,actual_stable=actual['gross_relative'],actual_direct=ad['gross_relative'],tilt_stable=tilt['gross_relative'],tilt_direct=td['gross_relative'],tilt_weight_gross_relative=er,native_tilt_endpoint_L1_relative=enderr,mean_delta=float(dm),variance=var)
  rows.append(row);tag=str(key);arr[tag+'_actual']=st;arr[tag+'_actual_mp']=rr;arr[tag+'_tilt']=st0;arr[tag+'_tilt_mp']=rr0
  if key[0] in chosen:continue
  chosen.add(key[0])
  for tiny in [1e-8,1e-12,1e-16]:
   d0,lam,var,res=solve_float(w,zz,tiny,0.);dr,lr,mur=solve_mp(w,zz,mf(tiny),mp.mpf(0));ds=np.zeros_like(a);ds[:,1]=d0;ref=[[mp.mpf(0),r,*([mp.mpf(0)]*6)] for r in dr]
   x,y,st,rr=run_source(a,ds,c,ref);er=float(mp.fsum(abs(mf(x)-y) for x,y in zip(d0,dr))/mp.fsum(abs(v) for v in dr))
   assert x['gross_relative']<1e-10 and er<1e-10
   row=dict(key=list(key),tiny_mean_shift=tiny,stable_gross=x['gross_relative'],direct_gross=y['gross_relative'],weight_gross=er,mean_shift_residual=float(abs(res)),number_residual_relative=float(abs(math.fsum(d0))/max(np.sum(abs(d0)),1e-300)))
   controls.append(row);arr[tag+str(tiny)+'_stable']=st;arr[tag+str(tiny)+'_mp']=rr
 out=dict(rows=rows,controls=controls,grids=[dict(key=list(k),**v) for k,v in grid.items()],source_sha=sha(S),prior_increment_sha=sha(Y/'source_increment.py'),scope='actual common-node represented pairs; exact finite exponential-family mean fit and 13-component source response; tiny mean shifts controlled, not native reprepare')
 (D/'TILT.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');np.savez_compressed(D/'TILT.npz',**arr)
 print('actual pairs',len(rows),'primal',max(r['primal_relative'] for r in rows),'stable',max(r['actual_stable'] for r in rows),'direct',max(r['actual_direct'] for r in rows),'tilt weight',max(r['tilt_weight_gross_relative'] for r in rows),'native weight',max(r['native_tilt_endpoint_L1_relative'] for r in rows))
 for ep in [1e-8,1e-12,1e-16]:
  t=[v for v in controls if v['tiny_mean_shift']==ep];print(ep,len(t),max(v['stable_gross'] for v in t),max(v['direct_gross'] for v in t),max(v['weight_gross'] for v in t))
if __name__=='__main__':main()
