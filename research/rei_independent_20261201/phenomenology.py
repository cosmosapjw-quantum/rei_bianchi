"""Conditional homogeneous benchmark, not a complete CAMB/CLASS or AX11 solver."""
import numpy as np
from scipy.special import expit
from scipy.integrate import quad, cumulative_simpson
from scipy.optimize import least_squares,brentq
from scipy.interpolate import PchipInterpolator
from pathlib import Path
import json,hashlib
H0=67.4*1e5/3.0856775814913673e24
OM=.315; OR=9.2e-5; OL=1-OM-OR; YHE=.2454; FHE=YHE/(4*(1-YHE))
G=6.67430e-8; MP=1.67262192369e-24; C=2.99792458e10; ST=6.6524587321e-25
NH0=(1-YHE)*(.0224/.674**2)*3*H0**2/(8*np.pi*G)/MP
AREF=1/21
def S(y,yr,d):
 if d<=0:raise ValueError("positive width")
 return expit(-2*(np.asarray(y)-yr)/d)
def primitive(y,yr,d):
 u=(yr-np.asarray(y))/d
 return .5*(y-d*(np.logaddexp(u,-u)-np.log(2)))
def phi(t):
 if t<0:raise ValueError("negative optical depth")
 if t<1e-4:return 1-t/2+t*t/6-t**3/24, .5-t/6+t*t/24-t**3/120
 p=-np.expm1(-t)/t
 return p,(1-p)/t
def inverse_gamma(x,xdot,alpha_ne,beta_ne):
 if not 0<=x<1:raise ValueError("inverse rate undefined at saturation")
 return (xdot+alpha_ne*x)/(1-x)-beta_ne
def deposit(e,l,r):
 if not l<=e<=r or r<=l:raise ValueError("bracket")
 return (r-e)/(r-l),(e-l)/(r-l)
class BG:
 def __init__(self,q,same_h=False):self.q=q;self.same_h=same_h
 @staticmethod
 def hf(a):return H0*np.sqrt(OM/a**3+OR/a**4+OL)
 def hs(self,a):
  s=self.q*self.hf(AREF)*(AREF/a)**3
  return (self.hf(a) if self.same_h else np.hypot(self.hf(a),s)),s
 def b(self,a):return quad(lambda l:self.hs(np.exp(l))[1]/self.hs(np.exp(l))[0],np.log(AREF),np.log(a),epsabs=1e-13)[0]
 def time(self,a):return quad(lambda l:1/self.hs(np.exp(l))[0],np.log(AREF),np.log(a),epsabs=1.,epsrel=1e-12)[0]
def ray_map(a0,b0,a1,b1,mu):
 dt=a0/a1*np.exp(b1-b0); dz=a0/a1*np.exp(-2*(b1-b0))
 mu=np.asarray(mu);r=np.sqrt(dt*dt*(1-mu*mu)+dz*dz*mu*mu)
 return r,dz*mu/r,dt*dt*dz/r**3
def tau(bg,xe,a0,a1):
 if a1<a0:raise ValueError("ordered endpoints")
 return C*ST*NH0*quad(lambda a:float(xe(a))/(a**4*bg.hs(a)[0]),a0,a1,epsabs=2e-10,epsrel=1e-8,limit=3000)[0]
def main():
 q=Path(__file__).resolve().parent; old=q.parent/'r118c4bc_neutral_control'/'THREE_LEVEL.npz'
 z=np.load(old);a=z['fixed_a_coordinate']; assert np.all(np.diff(a)>0)
 result={"scope":"actual T2 common samples only; fits descriptive; no z<4 extrapolation or likelihood","input":str(old.relative_to(q.parent)),"input_sha256":hashlib.sha256(old.read_bytes()).hexdigest(),"a_range":[float(a[0]),float(a[-1])],"n":len(a),"constants":{"H0_s":H0,"nH0_cm3":NH0,"fHe":FHE},"fits":{},"geometry":{}}
 cols=[a,1/a-1];hdr=['a','zbar']
 for case,qq in [('ZERO',0),('PLUS',.01)]:
  bg=BG(qq)
  # optical measure in ascending a; normalized to MD y units, arbitrary additive constant.
  yy=a**-1.5
  fine=np.linspace(a[0],a[-1],8193)
  clock=cumulative_simpson(1/(fine**4*bg.hs(fine)[0]),x=fine,initial=0)*1.5*H0*np.sqrt(OM)
  yopt=PchipInterpolator(fine,yy[0]-clock)(a)
  for field,amp,base in [('x_HII',1.,2e-4),('xe_per_H',1+FHE,2e-4)]:
   actual=z[f'fixed_a_{field}_T2_{case}']; interp=PchipInterpolator(a,actual)
   cols.append(actual);hdr.append(case+'_'+field)
   for name,y in [('MD',yy),('optical',yopt)]:
    fit=least_squares(lambda p:base+(amp-base)*S(y,*p)-actual,[np.interp(.5,actual,y),1.],bounds=([min(y)-20,1e-5],[max(y)+20,100]))
    yr,d=fit.x;pred=base+(amp-base)*S(y,yr,d)
    af=float(PchipInterpolator(y[::-1],a[::-1])(yr))
    r={"midpoint_zbar":1/af-1,"width_y":float(d),"rmse":float(np.sqrt(np.mean((actual-pred)**2))),"maxabs":float(np.max(np.abs(actual-pred)))}
    if field=='xe_per_H':
     # Same sample interpolation for data and fit; integrates exactly over given interval numerically.
     r.update(tau_native=tau(bg,interp,a[0],a[-1]),tau_fit=tau(bg,PchipInterpolator(a,pred),a[0],a[-1]))
    result["fits"][f'{case}_{field}_{name}']=r
    cols.append(pred);hdr.append(case+'_'+field+'_'+name)
  xe=PchipInterpolator(a,z[f'fixed_a_xe_per_H_T2_{case}']);ao=float(a[-1]);bo=bg.b(ao);zrel=.12;aas=ao/(1+zrel)
  rows=[]
  for mu in [0.,.5,1.]:
   ae=brentq(lambda x:ray_map(ao,bo,x,bg.b(x),mu)[0]-(1+zrel),a[0],ao)
   rows.append({"mu_observer":mu,"a_emitter_equal_observed_z":ae,"tau_same_slice":tau(bg,xe,aas,ao),"tau_equal_observed_z":tau(bg,xe,ae,ao)})
  result['geometry'][case]={"observer_a":ao,"observed_relative_z":zrel,"b_at_observer":bo,"rows":rows,"elapsed_s":bg.time(ao)}
 np.savetxt(q/'C1_CURVES.csv',np.column_stack(cols),delimiter=',',header=','.join(hdr),comments='')
 # exact closure witness for normalized energy U=1, shear s=1 in arbitrary units.
 result['M1_witness']={"U":1,"flux":0,"isotropic_Pparallel":1/3,"counterbeam_Pparallel":1,"difference_in_shear_work":-2}
 (q/'C1_RESULT.json').write_text(json.dumps(result,indent=2,allow_nan=False))
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()
