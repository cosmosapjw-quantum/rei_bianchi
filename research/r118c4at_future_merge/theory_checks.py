"""Finite hand checks; inverse-cube toy is not the production atomic provider."""
from fractions import Fraction as F
from pathlib import Path
import math,json
D=Path(__file__).resolve().parent
def cls(e):return sum(e>=b for b in [13.6,24.59,54.42])
def groups(a,rs):
 out=[]
 for e,n in sorted(a):
  if n==0:continue
  key=tuple(cls(e*r) for r in rs)
  if not out or out[-1][0]!=key:out.append((key,[]))
  out[-1][1].append((e,n))
 return out
def main():
 cuts=[13.6,24.59,54.42];count=0;refusals=0
 for b in cuts:
  for r in [.9,1.,1.1]:
   q=b/r;energies=[math.nextafter(q,-math.inf),q,math.nextafter(q,math.inf)]
   rs=[1.,r,(1+r)/2]
   for key,a in groups([(e,float(k+1))for k,e in enumerate(energies)],rs):
    n=math.fsum(w for e,w in a);u=math.fsum(e*w for e,w in a);mean=u/n
    if tuple(cls(mean*z) for z in rs)!=key:
     refusals+=1
     assert len(a)>1 # singleton should retain original bits
    else:
     assert all(tuple(cls(e*z)for z in rs)==key for e,w in a)
    count+=1
 # Exact rational conservation and charge finite difference.
 n1,n2,e1,e2=F(2,3),F(7,11),F(68,5),F(123,5)
 n=n1+n2;u=n1*e1+n2*e2;em=u/n
 assert n*em==u and min(e1,e2)<=em<=max(e1,e2)
 x,q,mu,f0,f1=F(1,2),F(3,2),F(397153,100000),F(1,12),F(1,11)
 assert (x+f1*q)/(1+mu*f1)-(x+f0*q)/(1+mu*f0)==(f1-f0)*(q-mu*x)/((1+mu*f1)*(1+mu*f0))
 # Pure inverse-cube smooth moments can miss a future discontinuous loss.
 e=[13.60001,13.60003];mean=sum(e)/2;r=13.6/13.600019
 chi=13.598434599702
 feat=lambda t:(t**-3,t**-3*(t-chi))
 old=[sum(feat(t)[j] for t in e)/2 for j in [0,1]]
 now=feat(mean);rel=[abs(a-b)/b for a,b in zip(now,old)]
 surv=sum(.5 for t in e if t*r>=13.6);merged=float(mean*r>=13.6)
 assert max(rel)<1e-6 and surv==.5 and merged==1
 guarded=groups([(t,.5)for t in e],[1.,r])
 assert len(guarded)==2
 assert groups([(14.,0.),(20.,0.)],[1.])==[]
 out=dict(assertion_tested='finite cut-adjacent grouping, exact rational moments/charge, two-packet smooth-feature counterexample',classification_groups=count,rounding_refusals=refusals,exact_rational_identities=True,counterexample=dict(energies_eV=e,future_ratio=r,current_toy_feature_relative=rel,survival_reference=surv,survival_current_merge=merged,guarded_groups=len(guarded)),upper100='source support only',status='FINITE_ASSERTIONS_VERIFIED')
 (D/'THEORY_CHECKS.json').write_text(json.dumps(out,indent=2)+'\n')
 print(json.dumps(out))
if __name__=='__main__':main()
