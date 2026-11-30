"""Two distinct positive closures of the same first-pair stock, exact remap-only test."""
import numpy as np,math,json,hashlib
from pathlib import Path
from numpy.polynomial.legendre import leggauss
from threshold_audit import read,provider,uniform,sha,put
D=Path(__file__).resolve().parent;B=Path.home()/'r118c4ap_rei_diagnostic/target/release/examples/c4ap_threshold'
def integrate(E,N,components,ratios):
 e=[];mass=[];lostN=0.;lostU=0.;work=0.;gx,gw=leggauss(32)
 for k,r in enumerate(ratios):
  work+=float(N[k]@E)*(1-r)
  for m,a,b in components[k]:
   if m==0:continue
   if a==b:
    q=r*a
    if q<E[0]:lostN+=m;lostU+=m*q
    else:e.append(q);mass.append(m)
    continue
   t=float(np.clip(E[0]/r,a,b));lostN+=m*(t-a)/(b-a);lostU+=r*m*(t-a)*(t+a)/(2*(b-a))
   if t<b:e.extend(r*((t+b)/2+(b-t)/2*gx));mass.extend(m*(b-t)/(b-a)*gw/2)
  for z,n in zip(E[2:],N[k,2:]):
   q=z*r
   if q<E[0]:lostN+=n;lostU+=n*q
   else:e.append(q);mass.append(n)
 return np.array(e),np.array(mass),lostN,lostU,work
def main():
 rows=[];raw={}
 for case in ['ZERO','PLUS']:
  s=read(D/f'{case}_STOCK.csv');nr=int(s['ray'].max())+1;ne=int(s['node'].max())+1;N=s['stock'].reshape(nr,ne);E=s['energy'].reshape(nr,ne)[0];rat=read(D/f'{case}_RATIOS.csv');g=read(D/f'{case}_NATIVE.csv')
  a=[];b=[]
  for n in N:
   m,l,u=uniform(E,n);a.append([(m,l,u)])
   # for n0<=n1: use 2*n0 of uniform [E0,E1], rest at E1. For other case symmetric.
   w=2*min(n[0],n[1]);b.append([(w,E[0],E[1]),(n[0]-w/2,E[0],E[0]),(n[1]-w/2,E[1],E[1])])
  for c in [a,b]:
   for n,p in zip(N,c):
    assert all(m>=0 for m,l,u in p)
    assert abs(sum(m for m,l,u in p)-sum(n[:2]))<1e-13*max(sum(n[:2]),1e-300)
    assert abs(sum(m*(l+u)/2 for m,l,u in p)-n[:2]@E[:2])<1e-13*max(n[:2]@E[:2],1e-300)
  for span in [1,64]:
   R=rat[(rat['span']==span)&(rat['split']==1)]['ratio'];q=g[(g['span']==span)&(g['split']==1)][0];fac=2.99792458e10*q['nH']*(1-q['xHII'])
   z=[integrate(E,N,c,R) for c in [a,b]]
   sig=provider(B,np.concatenate([v[0] for v in z]),case+f'_CLOSURES_{span}')
   for label,(en,m,bl,bu,w) in zip(['narrow_uniform','edge_uniform_plus_atom'],z):
    assert abs(math.fsum(m)+bl-N.sum())<1e-12*N.sum()
    assert abs(math.fsum(en*m)+bu+w-np.sum(N*E))<1e-12*np.sum(N*E)
    rate=fac*float(np.dot(m,[sig[v] for v in en]));rows.append(dict(case=case,span=span,closure=label,boundary_N=bl,boundary_U=bu,rate_per_H_s=rate,photon_work=w))
    raw[case+f'_{span}_{label}_energy']=en;raw[case+f'_{span}_{label}_stock']=m
 np.savez_compressed(D/'CLOSURES.npz',**raw);put(D/'CLOSURES.json',dict(scope='two different positive first-pair representations with identical initial N,U; exact characteristics and native cross section; no continuum physical selection',rows=rows,raw_sha=sha(D/'CLOSURES.npz')))
 print(rows,flush=True)
if __name__=='__main__':main()
