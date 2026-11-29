"""Forward derivative of pinned native provider, composed with spectral split.
Coefficients preserve source literals and active branch; no continuum claim.
"""
from pathlib import Path
import numpy as np,math,importlib.util
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ag_spectral_jvp'
spec=importlib.util.spec_from_file_location('c4ag_spectral',Y/'spectral_jvp.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);J=m.J
EV=1.602176634e-12;KB=1.380649e-16;CHI=np.array([13.598434599702,24.587389011,54.41776]);TEVK=11605.;TINY=1e-20;LCAP=69.07755278982137
J.ln=lambda a:J(np.log(a.v),a.d/a.v)
def capexp(a):return (-a if a.v<LCAP else J(-LCAP)).exp()
def poly(x,cs):
 # Direct source powers rather than changing fit coefficients.
 return sum((c*x**i for i,c in enumerate(cs)),J(0.))
def rates(t):
 if not 1.<float(t.v)<1e6:raise ValueError('PROVIDER_T_DOMAIN')
 te=t/TEVK;l=te.ln();low=bool(te.v<=.8)
 k1=poly(l,[-32.71396786375,13.53655609057,-5.739328757388,1.563154982022,-.2877056004391,.03482559773736999,-.00263197617559,.0001119543953861,-2.039149852002e-6]).exp()
 if low and k1.v<TINY:k1=J(TINY)
 k3=J(TINY) if low else poly(l,[-44.09864886561001,23.91596563469,-10.75323019821,3.058038757198,-.5685118909884001,.06795391233790001,-.005009056101857001,.0002067236157507,-3.649161410833e-6]).exp()
 k5=J(TINY) if low else poly(l,[-68.71040990212001,43.93347632635,-18.48066993568,4.701626486759002,-.7692466334492,.08113042097303,-.005324020628287001,.0001975705312221,-3.165581065665e-6]).exp()
 rrhe=3.92e-13/te**.6353
 k2=rrhe if t.v<=5500 else poly(l,[-28.61303380689232,-.7241125657826851,-.02026044731984691,-.002380861877349834,-.0003212605213188796,-.00001421502914054107,4.989108920299513e-6,5.755614137575758e-7,-1.856767039775261e-8,-3.071135243196595e-9]).exp()
 k6=3.36e-10/t.sqrt()/(t/1e3)**.2/(1+(t/1e6)**.7)
 dr=J(0.) if low else 1.54e-9*(1+.3/(8.099328789667/te).exp())/((40.49664394833662/te).exp()*te**1.5)
 ce=[7.5e-19*capexp(118348./t)/(1+(t/1e5).sqrt()),9.1e-27*capexp(13179./t)*t**(-.1687)/(1+(t/1e5).sqrt()),5.54e-17*capexp(473638./t)*t**(-.3970)/(1+(t/1e5).sqrt())]
 la=2*157807./t;rh=1.778e-29*t*la**1.965/(1+(la/.541)**.502)**2.697
 la=2*285335./t;rh1=3e-14*1.3806504e-16*t*la**.654
 la=2*631515./t;rh2=8*1.778e-29*t*la**1.965/(1+(la/.541)**.502)**2.697
 dc=J(0.) if low else 1.24e-13*t**(-1.5)*capexp(470000./t)*(1+.3*capexp(94000./t))
 ff=1.43e-27*t.sqrt()*(1.1+.34*(-(5.5-t.log10())**2/3).exp())
 flat=[k1,k3,k5,k2,rrhe,k6,dr,*ce,rh,rh1,rh2,dc,ff]
 branch=(low,bool(t.v<=5500),bool(k1.v==TINY),*(bool(v/float(t.v)>=LCAP) for v in [118348,13179,473638,470000,94000]))
 return flat,branch
def provider(u,du,nh,nhe,dt,tc):
 x,y,z,w=[J(a,b) for a,b in zip(u,du)]
 if not (0<x.v<1 and y.v>=0 and z.v>=0 and y.v+z.v<1 and w.v>0):raise ValueError('MATERIAL_DOMAIN')
 ne=nh*x+nhe*(y+2*z);ion=nh*x+nhe*y+4*nhe*z;t=2*nh*w*EV/(3*KB*(nh+nhe+ne));f=4*nhe*z/ion
 rt,branch=rates(t);ci=rt[:3];rr=rt[3:6];dr=rt[6];ce=rt[7:10];rc=rt[10:13];dc=rt[13];ff=rt[14]
 absorbers=[nh*(1-x),nhe*(1-y-z),nhe*y];ions=[nh*x,nhe*y,nhe*z]
 cev=[ne*a*b for a,b in zip(absorbers,ci)];rev=[ne*a*b for a,b in zip(ions,rr)];dev=ne*ions[1]*dr
 net=[cev[0]-rev[0],cev[1]-rev[1]-dev,cev[2]-rev[2]]
 chem=[dt*net[0]/nh,dt*(net[1]-net[2])/nhe,dt*net[2]/nhe]
 kinetic=sum((v*e*EV for v,e in zip(cev,CHI)),J(0.))+sum((ne*a*b for a,b in zip(ions,rc)),J(0.))+ne*ions[1]*dc+ne*absorbers[0]*ce[0]+ne*ne*ions[1]*ce[1]+ne*ions[1]*ce[2]
 k=dt*kinetic/(nh*EV);b=ne*ion*ff*dt/(nh*EV)
 clock=8.617333262145e-5*t/510998.9499961642*299792458.*6.6524587051e-29*ne*1e6*dt
 return dict(t=t,f=f,b=b,clock=clock,k=k,chem=chem,rates=rt,branch=branch)
def run(u,du,nh,nhe,dt,tc,bb,x,d0,cov,dl):
 p=provider(u,du,nh,nhe,dt,tc);d=J(d0.copy());stats=dict(clip=0,thick=0,min_knot=float('inf'))
 q1=m.compton(x,d,cov,dl,p['t']/tc,p['clock']/2,bb,stats);qf,qfs=m.ff(x,d,dl,p['t'],tc,p['f'],p['b'],bb,stats);q2=m.compton(x,d,cov,dl,p['t']/tc,p['clock']/2,bb,stats)
 g=[*p['chem'],-p['k']-q1-qfs-q2]
 # Values follow native stock-subtracted qf; derivatives use stable qfs.
 gn=[*p['chem'],-p['k']-q1-qf-q2]
 flat=[p['t'],J(tc),p['f'],p['b'],J(bb),p['clock'],*p['chem'],p['k'],q1,qf,q2,*gn,*p['rates']]
 vv=np.array([float(v.v) for v in flat]);dd=np.array([float(v.d) for v in flat]);dd[11]=qfs.d;dd[16]=g[3].d
 stats['branch']=p['branch'];stats['min_knot']=float(stats['min_knot']) if np.isfinite(stats['min_knot']) else None
 return vv,dd,d.v,d.d,stats

def stamp(u,nh,nhe,dt,tc,x):
 p=provider(u,np.zeros(4),nh,nhe,dt,tc);t=float(p['t'].v);gamma=13.605693122994/(8.617333262145e-5*t)
 ig=np.floor((np.log10(np.array([gamma,4*gamma]))+6)/.2).astype(int);ju=np.floor((np.log10(tc/t*x)+16)/.2).astype(int)
 return tuple(p['branch']),tuple(ig.tolist()),tuple(ju.tolist())
def smooth_guard(u,v,ep,nh,nhe,dt,tc,x):
 try:
  a=stamp(u,nh,nhe,dt,tc,x);return a==stamp(u+ep*v,nh,nhe,dt,tc,x)==stamp(u-ep*v,nh,nhe,dt,tc,x)
 except (ValueError,AssertionError):return False
