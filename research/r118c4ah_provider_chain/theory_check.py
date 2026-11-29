from fractions import Fraction as F
from pathlib import Path
import json,mpmath as m,hashlib
D=Path(__file__).resolve().parent
m.mp.dps=80
rows=[]
for ns,ws in [([-1,2],[2,3]),([-2,0,3],[1,2,3]),([3,0,-2],[3,2,1])]:
 p=[F(w,sum(ws)) for w in ws];mu=sum(a*b for a,b in zip(p,ns));t=[x-mu for x in ns];V=sum(a*b*b for a,b in zip(p,t));k3=sum(a*b**3 for a,b in zip(p,t))
 d=[a*b/V for a,b in zip(p,t)];dd=[a*((b*b-V)/V**2-b*k3/V**3) for a,b in zip(p,t)]
 assert sum(d)==0 and sum(dd)==0 and sum(x*a for x,a in zip(ns,d))==1 and sum(x*a for x,a in zip(ns,dd))==0
 if len(ns)==2:assert all(x==0 for x in dd)
 def mp(v):return m.mpf(v.numerator)/v.denominator if isinstance(v,F) else m.mpf(v)
 def fn(mean):
  def ave(lam):
   a=[mp(w)*m.exp(lam*mp(x)) for w,x in zip(ws,ns)];s=m.fsum(a);return m.fsum(x*v for x,v in zip(ns,a))/s
  lam=m.findroot(lambda l:ave(l)-mean,(-m.mpf('.1'),m.mpf('.1')))
  a=[mp(w)*m.exp(lam*mp(x)) for w,x in zip(ws,ns)];return m.fsum(v*mp(x)**2 for x,v in zip(ns,a))/m.fsum(a)
 ref=sum(a*x*x for a,x in zip(dd,ns));eps=m.mpf('1e-12');fd=(fn(mp(mu)+eps)-2*fn(mp(mu))+fn(mp(mu)-eps))/eps**2
 error=float(abs(fd-mp(ref)));assert error<1e-22
 rows.append(dict(nodes=ns,weights=ws,mean=str(mu),variance=str(V),curvature=[str(x) for x in dd],quadratic_second=str(ref),mp_second=str(fd),abs_error=error))
# Independent symbolic differentiation of native free-free fit.
for T in [1.1,10,100,5500,1e4,1e5,9e5]:
 t=m.mpf(T);u=m.mpf('5.5')-m.log10(t);g=m.mpf('1.1')+m.mpf('.34')*m.exp(-u*u/3)
 beta=m.mpf('.5')+(g-m.mpf('1.1'))/g*2*u/(3*m.log(10))
 fun=lambda x:m.mpf('1.43e-27')*m.sqrt(x)*(m.mpf('1.1')+m.mpf('.34')*m.exp(-(m.mpf('5.5')-m.log10(x))**2/3))
 assert abs(beta-t*m.diff(fun,t)/fun(t))<m.mpf('1e-70')
out=dict(status='finite_assertions_verified',exact_cases=rows,ff_temperatures=[1.1,10,100,5500,1e4,1e5,9e5],mp_dps=80,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
(D/'THEORY_CHECK.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
