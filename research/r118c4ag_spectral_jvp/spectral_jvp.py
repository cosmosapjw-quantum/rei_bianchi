"""Analytic directional differentiation of actual C3J spectral Compton/FF/Compton.
Primal order and table cells from native source; no chemistry-provider JVP claim.
"""
from pathlib import Path
import numpy as np,math,json,hashlib
D=Path(__file__).resolve().parent;R=D.parents[1];LOG=D/'capture_NATIVE.log';TABLE=D/'gauntff.dat'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class J:
 __array_priority__=1000
 def __init__(self,v,d=0.):self.v=np.asarray(v,float);self.d=np.broadcast_to(np.asarray(d,float),self.v.shape).copy()
 @staticmethod
 def c(x):return x if isinstance(x,J) else J(x)
 def __add__(a,b):b=J.c(b);return J(a.v+b.v,a.d+b.d)
 __radd__=__add__
 def __neg__(a):return J(-a.v,-a.d)
 def __sub__(a,b):return a+-J.c(b)
 def __rsub__(a,b):return J.c(b)+-a
 def __mul__(a,b):b=J.c(b);return J(a.v*b.v,a.d*b.v+a.v*b.d)
 __rmul__=__mul__
 def __truediv__(a,b):b=J.c(b);v=a.v/b.v;return J(v,(a.d-v*b.d)/b.v)
 def __rtruediv__(a,b):return J.c(b)/a
 def __pow__(a,p):return J(a.v**p,p*a.v**(p-1)*a.d)
 def exp(a):v=np.exp(a.v);return J(v,v*a.d)
 def expm1(a):return J(np.expm1(a.v),np.exp(a.v)*a.d)
 def log10(a):return J(np.log10(a.v),a.d/(a.v*np.log(10.)))
 def sqrt(a):v=np.sqrt(a.v);return J(v,a.d/(2*v))
 def sum(a):return J(math.fsum(a.v.ravel()),math.fsum(a.d.ravel()))
 def __getitem__(a,i):return J(a.v[i],a.d[i])
 def __setitem__(a,i,b):b=J.c(b);a.v[i]=b.v;a.d[i]=b.d
def sel(m,a,b):a=J.c(a);b=J.c(b);return J(np.where(m,a.v,b.v),np.where(m,a.d,b.d))
def table():
 rows=[]
 for l in TABLE.read_text().splitlines():
  s=l.split('#')[0].strip().split()
  if len(s)==81:rows.append([float(v) for v in s])
  if len(rows)==146:break
 a=np.array(rows);assert a.shape==(146,81);return a
G=table()
def gaunt(g,u,stats):
 a=(g.log10()+6)/.2;b=(u.log10()+16)/.2
 if np.any((a.v<0)|(a.v>80)) or np.any((b.v<0)|(b.v>145)):raise ValueError('GAUNT_DOMAIN')
 i=np.minimum(np.floor(a.v).astype(int),79);j=np.minimum(np.floor(b.v).astype(int),144);a=a-i;b=b-j
 # Derivative at an interior knot is only branch conditional; retain distance.
 d0=np.min(np.where(a.d!=0,np.minimum(abs(a.v),abs(1-a.v)),np.inf));d1=np.min(np.where(b.d!=0,np.minimum(abs(b.v),abs(1-b.v)),np.inf));stats['min_knot']=min(stats['min_knot'],float(d0),float(d1))
 return (1-b)*((1-a)*G[j,i]+a*G[j,i+1])+b*((1-a)*G[j+1,i]+a*G[j+1,i+1])
def mix(t,f,u,stats):
 g=13.605693122994/(8.617333262145e-5*t);return (1-f)*gaunt(g,u,stats)+f*gaunt(4*g,u,stats)
def sweep(x,d,cov,dl,theta,dt,bb,par,stats):
 i=np.arange(par,len(x)-1,2);j=i+1;xi=x[i];xj=x[j];dx=xj-xi;ci=xi**3*dl;cj=xj**3*dl;fi0=1/np.expm1(xi);fj0=1/np.expm1(xj);u=d[i];v=d[j];fi=fi0+u;fj=fj0+v
 assert np.min(fi.v)>=0 and np.min(fj.v)>=0
 dd=dx/theta;q=(-dd).exp();b=-(-dd).expm1();g=(xi*xj)**2*dd/(dx*b)
 j0=-g*fi0*(1+fj0)*np.exp(-dx)*(dx*(1-1/theta)).expm1();extra=g*b*cov[i];flux=extra+j0+g*((1+b*fi0)*v+(-q+b*fj0)*u+b*u*v)
 m=ci*fi+cj*fj;aa=g*b/(ci*cj);bc=g*(-(1+b*fi)/cj+(-q+b*fj)/ci);bt=g*(-1/cj-q/ci+b*m/(ci*cj));cc=g*m/cj;disc=(bt*bt+4*aa*cc+4*aa*extra).sqrt();z=-(-disc*dt).expm1();den=disc*(2-z)-bc*z
 assert np.min(den.v)>0
 tr=2*flux*z/den;lo=-ci*fi;hi=cj*fj;tol=64*np.finfo(float).eps*m.v
 if np.any((tr.v<lo.v-tol)|(tr.v>hi.v+tol)):raise ValueError('COMPTON_DOMAIN')
 low=tr.v<lo.v;high=tr.v>hi.v;stats['clip']+=int(np.sum(low|high));tr=sel(low,lo,sel(high,hi,tr))
 d[i]=u+tr/ci;d[j]=v-tr/cj
 return (-bb*15/np.pi**4*dx*tr).sum()
def compton(x,d,cov,dl,theta,clock,bb,stats):
 a=sweep(x,d,cov,dl,theta,clock/2,bb,0,stats);a+=sweep(x,d,cov,dl,theta,clock,bb,1,stats);a+=sweep(x,d,cov,dl,theta,clock/2,bb,0,stats);return a
def ff(x,d,dl,t,tc,f,b,bb,stats):
 l0=np.log(1e-10);dq=(np.log(60)-l0)/2048.;q=np.exp(l0+dq*np.arange(2049));w=np.where(np.arange(2049)%2==0,2.,4.);w[[0,-1]]=1
 gn=(w*q*np.exp(-q)*mix(t,f,J(q),stats)).sum()*dq/3
 u=(tc/t)*x;p=bb*15/np.pi**4*x**4*dl;g=mix(t,f,u,stats);amp=b/gn*u*g*dl;tau=amp*(-(-u).expm1())/p;fp=1/np.expm1(x);fe=1/u.expm1();a=fe-fp-d;delta=a*(-(-tau).expm1())
 # Stable analytic energy derivative; original owner reports next-d. Retain both.
 new=sel(tau.v>36,fe-fp+(d-(fe-fp))*(-tau).exp(),d+delta);stats['thick']+=int(np.sum(tau.v>36));assert np.min(new.v+fp)>=0
 dr=new-d;stable=delta
 out=(p*dr).sum();stableout=(p*stable).sum()
 d[:]=new
 return out,stableout
def run(x,d0,cov,dl,params,dir,ep=0.):
 t,tc,frac,b,bb,clock=params
 a,f,z,c=[(1.,0.,0.,0.),(0.,frac*(1-frac),0.,0.),(0.,0.,1.,0.),(0.,0.,0.,1.),(1.,.2*frac*(1-frac),.7,.3)][dir]
 t=J(t*(1+a*ep),t*a);f=J(frac+f*ep,f);b=J(b*(1+z*ep),b*z);clock=J(clock*(1+c*ep),clock*c);d=J(d0.copy());stats=dict(clip=0,thick=0,min_knot=float('inf'))
 q1=compton(x,d,cov,dl,t/tc,clock/2,bb,stats);q2,q2s=ff(x,d,dl,t,tc,f,b,bb,stats);q3=compton(x,d,cov,dl,t/tc,clock/2,bb,stats)
 vals=np.array([q1.v,q2.v,q3.v]);der=np.array([q1.d,q2s.d,q3.d]);stable=np.array([q1.v,q2s.v,q3.v]);return vals,der,d.v,d.d,stable,stats
def main():
 a={};nodes={};fd={};fnode={};refusals=[]
 for l in LOG.open():
  v=l.strip().split(',');tag=v[0]
  if tag=='C4AG_SPEC':a[int(v[1])]=dict(params=np.array(v[2:8],float),dl=float(v[8]),n=int(v[9]));nodes[int(v[1])]=[]
  elif tag=='C4AG_SPEC_BASE':a[int(v[1])]['base']=np.array(v[2:],float)
  elif tag=='C4AG_SPEC_NODE':nodes[int(v[1])].append((int(v[2]),np.array(v[3:],float)))
  elif tag=='C4AG_SPEC_FD':fd[(int(v[1]),int(v[2]),float(v[3]))]=np.array(v[4:],float)
  elif tag=='C4AG_SPEC_FD_NODE':fnode.setdefault((int(v[1]),int(v[2]),float(v[3])),[]).append((int(v[4]),float(v[5])))
  elif tag in ['C4AG_SPEC_REFUSED','C4AG_CAPTURE_REFUSED']:refusals.append(v)
 assert len(a)==4;rows=[];arr={}
 for id,v in a.items():
  ns=sorted(nodes[id]);assert len(ns)==v['n']==1024 and [i for i,_ in ns]==list(range(v['n']))
  z=np.stack([q for _,q in ns]);x,d,cov,final=z.T;arr[f'{id}_state']=z
  for j in range(5):
   primal,der,y,dy,stable,stats=run(x,d,cov,v['dl'],v['params'],j);scale=np.maximum(abs(v['base']),1e-300)
   # Absolute/gross metrics for cancellation-dominated FF net and native stocks.
   state_rel=float(np.linalg.norm(y-final)/max(np.linalg.norm(final),1e-300));base_rel=abs(primal-v['base'])/scale
   ladder=[]
   for ep in [1e-3,1e-5,1e-7]:
    if (id,j,ep) not in fd or (id,j,-ep) not in fd:ladder.append(dict(ep=ep,status='NATIVE_REFUSED'));continue
    native=(fd[id,j,ep]-fd[id,j,-ep])/(2*ep)
    py=(run(x,d,cov,v['dl'],v['params'],j,ep)[4]-run(x,d,cov,v['dl'],v['params'],j,-ep)[4])/(2*ep)
    err=abs(native-der)/np.maximum(abs(der),1e-300);err2=abs(py-der)/np.maximum(abs(der),1e-300)
    ladder.append(dict(ep=ep,status='OK',native=native.tolist(),native_abs_error=abs(native-der).tolist(),native_relative=err.tolist(),stable_fd_relative=err2.tolist()))
   v0=dict(id=id,dir=j,primal=primal.tolist(),native_base=v['base'].tolist(),stable_energy=stable.tolist(),primal_relative=base_rel.tolist(),state_relative=state_rel,derivative=der.tolist(),clip=stats['clip'],thick=stats['thick'],min_knot=stats['min_knot'] if np.isfinite(stats['min_knot']) else None,ladder=ladder)
   if j==4 and (id,j,1e-5) in fnode and (id,j,-1e-5) in fnode:
    f1=np.array([v for _,v in sorted(fnode[id,j,1e-5])]);f0=np.array([v for _,v in sorted(fnode[id,j,-1e-5])]);f=(f1-f0)/(2e-5);v0['stock_fd_relative']=float(np.linalg.norm(f-dy)/max(np.linalg.norm(dy),1e-300));arr[f'{id}_stock_fd']=f
   arr[f'{id}_{j}_dy']=dy;arr[f'{id}_{j}_der']=der;rows.append(v0)
   print(id,j,'base',base_rel,'state',state_rel,'der',der,'FD',[(r['ep'],r.get('native_relative')) for r in ladder],flush=True)
 (D/'SPECTRAL.json').write_text(json.dumps(dict(rows=rows,refusals=refusals,source_sha=sha(LOG),table_sha=sha(TABLE),spectral_source_sha=sha(D/'spectral_ff_original.rs'),scope='actual native spectral subflow forward-mode derivatives on fixed Gaunt cells, provider chemistry excluded; finite native FD and stable ideal energy FD separate'),indent=2,allow_nan=False)+'\n');np.savez_compressed(D/'SPECTRAL.npz',**arr)
if __name__=='__main__':main()
