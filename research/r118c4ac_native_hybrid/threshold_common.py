"""Continuous common-partition finite source increment for actual changed C4K topology.
Verner and bounded-exponential closure exactly identified; native discrete tilt/truncation
may differ. No arbitrary pairing of different native quadrature nodes."""
from pathlib import Path
import sys,json,hashlib,math,importlib.util
import numpy as np,mpmath as mp
from numpy.polynomial.legendre import leggauss
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ab_ax11_affine';P=D.parent/'r118c4k_moving_nodes';R=D.parents[1]
sp=importlib.util.spec_from_file_location('ab_source_inc',Y/'source_increment.py');ab=importlib.util.module_from_spec(sp);sp.loader.exec_module(ab)
mp.mp.dps=65
TH=[13.60,24.59,54.42];PARAM=[(13.60,.4298,5.475e4,32.88,2.963,0.,0.,0.),(24.59,13.61,949.2,1.469,3.188,2.039,.4434,2.136),(54.42,1.720,1.369e4,32.88,2.963,0.,0.,0.)]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def mpf(x):return mp.mpf(float(x))
def shape(c):
 lo,hi,N,mean,r=c[9],c[10],c[8],c[1],c[0]
 # solve exact continuous exponential mean in normalized support
 l,h,m=map(mpf,[lo,hi,mean]);eta=(2*m-l-h)/(h-l)
 if eta==0:b=mp.mpf(0)
 else:
  sign=mp.sign(eta);a=abs(eta);g=3*a if a<mp.mpf('.4') else 1/(1-a)
  b=sign*mp.findroot(lambda b:mp.coth(b)-1/b-a,(g*.99,g*1.01),tol=mp.mpf('1e-57'))
  assert abs(mp.coth(b)-1/b-eta)<mp.mpf('1e-50')
 return l,h,mpf(N),b,mpf(r)
def density(s,q):
 l,h,N,b,r=s;t=2*(q-l)/(h-l)-1;ab=abs(b);z=2 if b==0 else -mp.expm1(-2*ab)/ab
 return N*2/(h-l)*mp.exp(b*t-ab)/z
def sigma(e):
 out=[];ex=[]
 for pp,bind in zip(PARAM,ab.TH):
  et,e0,s0,ya,p,yw,y0,y1=map(mpf,pp)
  if e<et:out.append(mp.mpf(0));ex.append(mp.mpf(0));continue
  x=e/e0-y0;y=mp.sqrt(x*x+y1*y1);out.append(s0*((x-1)**2+yw*yw)*y**(p/2-mp.mpf('5.5'))*(1+mp.sqrt(y/ya))**(-p)*mpf(1e-18));ex.append(e-mpf(bind))
 return out+ex
def value(s,q,w,c):
 return [q,density(s,q)*w,*sigma(q*s[-1])]
def common(a,b):
 l,h=a[:2];assert a[:2]==b[:2] and a[2]==b[2]
 ee=sorted(set([l,h]+[mpf(t)/s[-1] for s in [a,b] for t in TH if l<mpf(t)/s[-1]<h]))
 # include <=3 exponential units per panel, including steep cases, preserving exact thresholds.
 points=[]
 for x,y in zip(ee[:-1],ee[1:]):
  m=max(1,int(mp.ceil(2*max(abs(a[3]),abs(b[3]))*(y-x)/(h-l)/3)))
  points.extend(x+(y-x)*j/m for j in range(m))
 return points+[h]
def run(c0,c1,n):
 a,b=shape(c0),shape(c1);edges=common(a,b);t,w=leggauss(n)
 st=[];dr=[];mpref=[];jump=[];base=[];end=[]
 for l,r in zip(edges[:-1],edges[1:]):
  mask0=[(l+r)/2*a[-1]>=mpf(x) for x in TH];mask1=[(l+r)/2*b[-1]>=mpf(x) for x in TH]
  for u,v in zip(t,w):
   q=(l+r)/2+(r-l)*mpf(u)/2;ww=(r-l)*mpf(v)/2
   # Continuous high precision evaluation on common represented quadrature.
   p0=value(a,q,ww,c0);p1=value(b,q,ww,c1);r0=ab.output(p0,c0,True);r1=ab.output(p1,c1,True)
   rr=[y-x for x,y in zip(r0,r1)];mpref.append(rr);base.append(r0);end.append(r1)
   x0=np.array(list(map(float,p0)));dd=np.array([float(y-x) for x,y in zip(p0,p1)])
   z=ab.diff(x0,dd,c0);st.append(z)
   dr.append(np.array(ab.output(np.array(list(map(float,p1))),c1))-np.array(ab.output(x0,c0)))
   if mask0!=mask1:jump.append(rr)
 ref=ab.sum_mp(mpref);gross=np.array([float(mp.fsum(abs(x) for x in v)) for v in zip(*mpref)])
 return dict(ref=ref,gross=gross,stable=ab.sum_float(st),direct=ab.sum_float(dr),base=ab.sum_mp(base),end=ab.sum_mp(end),jump=ab.sum_mp(jump) if jump else [mp.mpf(0)]*13,panels=len(edges)-1,beta=[float(a[3]),float(b[3])])
def main():
 cases,nodes=ab.read();rows=[];arr={}
 selected=[]
 for key,c in cases.items():
  if key[2]==0:continue
  a=(key[0],0,0.);x=nodes[a];y=nodes[key];same=len(x)==len(y) and np.array_equal(x[:,2:5]>0,y[:,2:5]>0)
  if not same or (key[0]==0 and key[2]==.0001):selected.append((a,key,not same))
 assert len(selected)==6
 for base,key,changed in selected:
  a,b=cases[base],cases[key];assert np.array_equal(a[2:8],b[2:8])
  v=run(a,b,16);u=run(a,b,32)
  rr=np.array(list(map(float,u['ref'])));gross=u['gross'];refgap=ab.metric(np.array(list(map(float,v['ref']))),u['ref'],gross)
  stable=ab.metric(u['stable'],u['ref'],gross);direct=ab.metric(u['direct'],u['ref'],gross)
  # Native endpoint captures use positive tilt and truncated tails; compare separately.
  pa=ab.metric(a[12:],u['base'],np.maximum(abs(a[12:]),np.array(list(map(float,map(abs,u['base']))))))
  pb=ab.metric(b[12:],u['end'],np.maximum(abs(b[12:]),np.array(list(map(float,map(abs,u['end']))))))
  native=ab.metric(b[12:]-a[12:],u['ref'],gross)
  js=np.array(list(map(float,u['jump'])));jscale=np.array([float(abs(x)) for x in u['ref']]);jfrac=np.divide(abs(js),gross,out=np.zeros(13),where=gross>0)
  assert refgap['gross_relative']<1e-10 and stable['gross_relative']<1e-12
  row=dict(key=list(key),topology_changed=changed,base_nodes=len(nodes[base]),new_nodes=len(nodes[key]),panels=u['panels'],beta=u['beta'],quadrature_refinement=refgap['gross_relative'],stable=stable['gross_relative'],direct=direct['gross_relative'],native_endpoint_delta=native['gross_relative'],native_primal_max=max(pa['gross_relative'],pb['gross_relative']),threshold_panel_max_fraction=float(jfrac.max()),threshold_panel_fraction=jfrac.tolist())
  rows.append(row);arr[str(key)+'_ref']=rr;arr[str(key)+'_jump']=js;arr[str(key)+'_gross']=gross;arr[str(key)+'_stable']=u['stable'];print(json.dumps(row),flush=True)
 out=dict(rows=rows,source_sha=sha(P/'1024_4_base.log'),transport_sha=sha(P/'instrumented_transport.rs'),provider_sha=sha(R/'rust/rei_microphysics/src/atomic_provider.rs'),closure_sha=sha(R/'rust/rei_microphysics/src/axbi_q_closure.rs'),prior_increment_sha=sha(Y/'source_increment.py'),scope='actual changed-topology captures, common continuous bounded-exponential measure, split threshold panels; independent mp65 integrand/GL16-32 refinement; native discrete tilt and tail not identical; no new native patch')
 (D/'THRESHOLD.json').write_text(json.dumps(out,indent=2)+'\n');np.savez_compressed(D/'THRESHOLD.npz',**arr)
if __name__=='__main__':main()
