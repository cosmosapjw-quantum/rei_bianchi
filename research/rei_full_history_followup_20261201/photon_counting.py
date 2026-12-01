"""Photon-counting reference with the actual AXBI emissivity and fixed-temperature
H-only chemistry. Deliberately no helium photoabsorption/redshift, no fitted x_e.
Q is a two-phase count fraction, x is homogeneous local fraction.
"""
from pathlib import Path
import json,hashlib,sys
import numpy as np
from scipy.integrate import solve_ivp,quad
from scipy.constants import c,physical_constants
from scipy.interpolate import PchipInterpolator
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'rei_independent_20261201'))
from phenomenology import BG,NH0,H0,OM,FHE,C,ST,AREF,tau
AEND=.2; Mpc=3.0856775814913673e24
def alpha_A(T):
 l=np.log(T/11605.)
 return np.exp(np.polynomial.polynomial.polyval(l,[-28.61303380689232,-.7241125657826851,-.02026044731984691,-.002380861877349834,-.0003212605213188796,-.00001421502914054107,4.989108920299513e-6,5.755614137575758e-7,-1.856767039775261e-8,-3.071135243196595e-9]))
def source(a):
 zp=1/a;sfr=.015*zp**2.7/(1+(zp/2.9)**5.6)
 return .2*10**(1/(.00038*.002**.227+.01858)-np.log10(2.55))*sfr/Mpc**3/NH0
def sigmaH(e):
 x=e/.4298;return 5.475e4*(x-1)**2*x**(2.963/2-5.5)*(1+np.sqrt(x/32.88))**(-2.963)*1e-18
def sigbar():
 kT=8.617333262145e-5*50000
 b=lambda e:e*e/np.expm1(e/kT)
 return quad(lambda e:b(e)*sigmaH(e)/1e-18,13.6,100,epsabs=1e-11)[0]/quad(b,13.6,100)[0]*1e-18
def run(bg,kind,clump,rtol,sg):
 a=np.geomspace(AREF,AEND,4097);u=np.log(a);x0=2e-4;al=alpha_A(1e4)
 # Q and homogeneous prompt x: conserved count with surplus after saturation.
 # No spectral leak. Q/x cap is a physical complementarity boundary, not clipping.
 if kind!='reservoir':
  power=1 if kind=='Q' else 2
  def f(u,y):
   a=np.exp(u);s=source(a);r=clump*al*NH0/a**3*y[0]**power;h=bg.hs(a)[0]
   return np.array([s-r,s,r])/h
  def hit(t,y):return y[0]-1
  hit.terminal=True;hit.direction=1
  z=solve_ivp(f,(u[0],u[-1]),[x0,0.,0.],events=hit,dense_output=True,method='DOP853',rtol=rtol,atol=rtol*1e-3)
  assert z.success
  uf=z.t[-1];i=u<=uf;x=np.ones_like(u);emit=np.empty_like(u);rec=emit.copy();extra=np.zeros_like(u)
  x[i],emit[i],rec[i]=z.sol(u[i]);end=z.y[:,-1]
  if np.any(~i):
   assert abs(end[0]-1)<1e-10
   for j in np.flatnonzero(~i):
    emit[j]=end[1]+quad(lambda v:source(np.exp(v))/bg.hs(np.exp(v))[0],uf,u[j],epsabs=rtol)[0]
    rec[j]=end[2]+quad(lambda v:clump*al*NH0/np.exp(3*v)/bg.hs(np.exp(v))[0],uf,u[j],epsabs=rtol)[0]
   extra[~i]=emit[~i]-rec[~i]-(1-x0)
   assert min(extra[~i])>=-1e-10
  P=extra
 else:
  def f(u,y):
   a=np.exp(u);x,P,S,R=y;nh=NH0/a**3;r=clump*al*nh*x*x;absorb=C*nh*sg*(1-x)*P;s=source(a);h=bg.hs(a)[0]
   return np.array([absorb-r,s-absorb,s,r])/h
  z=solve_ivp(f,(u[0],u[-1]),[x0,0.,0.,0.],t_eval=u,rtol=rtol,atol=rtol*1e-3,method='Radau')
  assert z.success; x,P,emit,rec=z.y
 assert x.min()>=-1e-10 and x.max()<=1+1e-9 and P.min()>=-1e-9
 ledger=x-x0+P+rec-emit;assert max(abs(ledger))<1e-7
 def z_at(f):return 1/np.interp(f,x,a)-1 if x[-1]>=f else None
 xe=PchipInterpolator(a,x)
 return dict(kind=kind,clumping=clump,q=bg.q,alpha_A_cm3_s=al,sigma_grey_cm2=sg,rtol=rtol,x_end=float(x[-1]),unused_photons_per_H=float(P[-1]),emitted=float(emit[-1]),recombined=float(rec[-1]),max_count_error=float(max(abs(ledger))),z50=z_at(.5),z90=z_at(.9),z99=z_at(.99),tau=tau(bg,xe,a[0],a[-1])),dict(a=a,x=x,P=P,emit=emit,rec=rec)
def main():
 sg=sigbar();rows=[];raw={}
 for q in [0.,.01,-.01]:
  for kind,Cc in [('Q',1.),('prompt_x',1.),('reservoir',1.),('Q',3.)]:
   r,z=run(BG(q),kind,Cc,1e-9,sg);r2,z2=run(BG(q),kind,Cc,1e-11,sg);r2['max_refinement_x']=float(max(abs(z['x']-z2['x'])));r2['max_refinement_P']=float(max(abs(z['P']-z2['P'])));assert r2['max_refinement_x']<2e-6
   key=f'q{q}_{kind}_{Cc}';raw.update({key+'_'+k:v for k,v in z2.items()});rows.append(r2);print(key,r2,flush=True)
 np.savez_compressed(D/'CLASSICAL_COUNTS.npz',**raw)
 (D/'CLASSICAL_COUNTS.json').write_text(json.dumps(dict(scope='actual MD14 conditional emissivity; controlled H-only fixed T=10000 K, native Case A coefficient, grey no-redshift reservoir, prompt two-phase vs homogeneous limit, not a physical HHe temperature history',rows=rows,raw_sha=hashlib.sha256((D/'CLASSICAL_COUNTS.npz').read_bytes()).hexdigest()),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
