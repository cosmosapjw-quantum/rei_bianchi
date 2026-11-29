"""Finite affine source increments; actual C4K captured nodes + controlled optical-depth ladder.
No source rerun or production solver mutation. Ledger reference is represented binary64 operands."""
from pathlib import Path
import math,json,hashlib
import numpy as np
import mpmath as mp
D=Path(__file__).resolve().parent;H=Path.home()
S=D.parent/'r118c4k_moving_nodes'/'1024_4_base.log'
B=H/'worktrees/bass-r109-native-20261124/research/r118c4z_rate_live_line/NATIVE.log'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
mp.mp.dps=80
G,W=np.polynomial.legendre.leggauss(32);G=(G+1)/2;W=W/2
def phi(z):
 return -math.expm1(-z)/z if z else 1.
def psi(z):
 if z<.1:return math.fsum((-z)**k/math.factorial(k+2) for k in range(18))
 return (1-phi(z))/z
def v(a,b,z):
 return a*math.exp(-z)+b*phi(z),a*phi(z)+b*psi(z),z*(a*phi(z)+b*psi(z))
def diff(a,b,z,da,db,dz):
 q=z+dz
 if max(z,q)<30:
  dphi=math.fsum(float(w)*math.exp(-z*float(t))*math.expm1(-dz*float(t)) for t,w in zip(G,W))
  dpsi=math.fsum(float(w)*(1-float(t))*math.exp(-z*float(t))*math.expm1(-dz*float(t)) for t,w in zip(G,W))
 else:
  dphi=(math.exp(-z)*(-math.expm1(-dz))-phi(z)*dz)/q
  dpsi=(-dphi-psi(z)*dz)/q
 dn=math.fsum([a*math.exp(-z)*math.expm1(-dz),da*math.exp(-q),b*dphi,db*phi(q)])
 dm=math.fsum([a*dphi,da*phi(q),b*dpsi,db*psi(q)])
 m=v(a,b,z)[1];de=math.fsum([z*dm,dz*m,dz*dm])
 return dn,dm,de
def mv(a,b,z):
 p=-mp.expm1(-z)/z if z else mp.mpf(1);q=(1-p)/z if z else mp.mpf('.5')
 m=a*p+b*q;return a*mp.exp(-z)+b*p,m,z*m
def err(x,y):return float(abs(mp.mpf(x)-y)/max(abs(y),mp.mpf('1e-100')))
def two_diff(a,b):
 x=a-b;bv=a-x;av=x+bv;return x,(a-av)+(bv-b)
def main():
 cases={};nodes={}
 for l in S.open():
  a=l.strip().split(',')
  if a[0]=='C4K_CASE' and float(a[3])==0:
   key=tuple(map(int,a[1:3]));cases[key]=list(map(float,a[4:]));nodes[key]=[]
  elif a[0]=='C4K_NODE' and float(a[3])==0:
   key=tuple(map(int,a[1:3]));nodes[key].append(list(map(float,a[5:])))
 data=[];parity=[]
 for key,c in cases.items():
  r,mean,scheme,nh,dt,*rest=c;den=rest[:3];N,lo,hi,n=rest[3:7];out=rest[7:]
  ns=nodes[key];assert len(ns)==int(n)
  if scheme not in (1,2):continue
  ns2=[]
  for q,num,s0,s1,s2,*ex in ns:
   z=dt*29979245800.*math.fsum(x*y for x,y in zip(den,[s0,s1,s2]));a,b=(num,0.) if scheme==1 else (0.,num)
   data.append((str(key),a,b,z));ns2.append((q,a,b,z))
  got=math.fsum(v(a,b,z)[0] for q,a,b,z in ns2);ab=math.fsum(v(a,b,z)[2] for q,a,b,z in ns2)
  parity.append(dict(key=str(key),scheme=int(scheme),nodes=len(ns2),stock_rel=abs(got-out[0])/max(abs(out[0]),1e-300),absorption_rel=abs(ab-sum(out[8:11]))/max(abs(ab),1e-300)))
 assert data and max(x['stock_rel'] for x in parity)<1e-11 and max(x['absorption_rel'] for x in parity)<1e-10,parity
 controlled=[('controlled',.7,.3,z) for z in [1e-16,1e-12,1e-8,1e-4,.05,1.,10.,29.,30.,100.,1000.]]
 rows=[]
 for label,a,b,z in data+controlled:
  for ep in [1e-3,1e-8,1e-12]:
   da=a*ep;db=-b*ep*.37;dz=z*ep*.23
   o=diff(a,b,z,da,db,dz);aa,bb,zz,dda,ddb,ddz=map(mp.mpf,[a,b,z,da,db,dz]);m0=mv(aa,bb,zz);m1=mv(aa+dda,bb+ddb,zz+ddz);ref=[y-x for x,y in zip(m0,m1)]
   r0=v(a,b,z);r1=v(a+da,b+db,z+dz);direct=[y-x for x,y in zip(r0,r1)]
   rows.append(dict(label=label,eps=ep,z=z,stable=[err(x,y) for x,y in zip(o,ref)],direct=[err(x,y) for x,y in zip(direct,ref)],absorption_stock_subtract=err(a+b-r0[0],m0[2]),absorption_stable=err(r0[2],m0[2])))
 # Exact represented delta R=sum signed owner increments, init cancels.
 probes={}
 for l in B.open():
  if l.startswith('PROBE,H_pair,'):
   f=l.strip().split(',');probes[float(f[2])]=list(map(float,f[3:]))
 plus,minus=probes[.001],probes[-.001];sign=[1,1,1,1,1,-1,1];p=plus[1:8];m=minus[1:8]
 ref=mp.fsum(mp.mpf(s)*(mp.mpf(a)-mp.mpf(b)) for s,a,b in zip(sign,p,m))
 direct=sum(s*a for s,a in zip(sign,p))-sum(s*b for s,b in zip(sign,m));comp=math.fsum(s*(a-b) for s,a,b in zip(sign,p,m));exp=math.fsum(s*v for s,a,b in zip(sign,p,m) for v in two_diff(a,b))
 ledger=dict(terms=['primary','thermal','binding','cool','spectral','minus_source','work'],reference=float(ref),native_difference=plus[8]-minus[8],direct=direct,compensated=comp,expansion=exp,relative_direct=err(direct,ref),relative_compensated=err(comp,ref),relative_expansion=err(exp,ref),scope='exact difference of captured represented operands; does not recover earlier rounded owner values')
 assert ledger['relative_expansion']<1e-14
 result=dict(source_sha=sha(S),probe_sha=sha(B),affine_sha=sha(D/'AFFINE_R141.rs'),actual_nodes=len(data),controlled_nodes=len(controlled),parity=parity,rows=rows,ledger=ledger)
 (D/'INCREMENT.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
 print('nodes',len(data),'parity max',max(x['stock_rel'] for x in parity),max(x['absorption_rel'] for x in parity),'ledger',ledger)
 for ep in [1e-3,1e-8,1e-12]:
  for lane in ['actual','controlled']:
   q=[x for x in rows if x['eps']==ep and (x['label']=='controlled')==(lane=='controlled')]
   print(ep,lane,'stable max',np.max([x['stable'] for x in q],axis=0),'direct max',np.max([x['direct'] for x in q],axis=0))
 assert max(max(x['stable']) for x in rows)<1e-9
if __name__=='__main__':main()
