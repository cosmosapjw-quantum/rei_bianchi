"""Frozen-state electron/opacity sensitivity on actual pinned native AX08 rows.
No changed-history file is produced and no altered-composition kinetics is claimed.
"""
from pathlib import Path
import csv,io,gzip,hashlib,json,subprocess as sp
import numpy as np
D=Path(__file__).resolve().parent;R=D.parents[1]
REV='38fa3f3920b1b8f45a6b790b36b1143c4da4a285'
FILE='research/rei_axbi_owner_loop_20261115/results/abundances.csv.gz'
YHE=.2454;MU=3.97153;F0=YHE/(4*(1-YHE));F1=YHE/(MU*(1-YHE))
C_CM=299792458.*100;SIGMA_T_CM2=6.6524587321e-29*1e4
def integral(t,y):
 return float(np.sum(np.diff(t).astype(np.longdouble)*(y[:-1].astype(np.longdouble)+y[1:].astype(np.longdouble))/2))
def main():
 raw=sp.check_output(['git','-C',str(R),'show',REV+':'+FILE])
 rows=list(csv.DictReader(io.StringIO(gzip.decompress(raw).decode())));cases=sorted({r['case'] for r in rows})
 out={};arrays={}
 for case in cases:
  rr=[r for r in rows if r['case']==case]
  a={k:np.asarray([float(r[k])for r in rr]) for k in rr[0] if k!='case'}
  assert all(np.isfinite(v).all()for v in a.values())
  t=a['time_s'];assert np.all(np.diff(t)>0)
  x,y,z=a['x_HII'],a['x_HeII'],a['x_HeIII'];q=y+2*z;nh=a['nH_proper_cm3'];xe=a['xe_per_H']
  charge=x+F0*q;charge_error=float(np.max(abs(charge-xe)));assert charge_error<3e-15
  delta=(F1-F0)*q;delta_direct=(x+F1*q)-charge
  identity=float(np.max(abs(delta-delta_direct)));assert identity<3e-16
  ne_stored=a['ne_proper_cm3'];ne=nh*charge;commutator=ne_stored-ne;commutator_relative=float(np.max(abs(commutator)/np.maximum(ne_stored,1e-300)))
  rho_pref=nh*(1+MU*F0)
  delta_ne_rho=rho_pref*(F1-F0)*(q-MU*x)/((1+MU*F1)*(1+MU*F0))
  direct=rho_pref*((x+F1*q)/(1+MU*F1)-(x+F0*q)/(1+MU*F0))
  assert np.max(abs(direct-delta_ne_rho))<1e-18
  opacity=C_CM*SIGMA_T_CM2*ne;dop=C_CM*SIGMA_T_CM2*nh*delta;dop_rho=C_CM*SIGMA_T_CM2*delta_ne_rho
  tau=integral(t,opacity);dtau=integral(t,dop);rho_tau=integral(t,dop_rho);tau_commutator=integral(t,C_CM*SIGMA_T_CM2*commutator)
  dec={}
  for stride in [2,4,8]:
   ids=np.unique(np.r_[np.arange(0,len(t),stride),len(t)-1])
   dec[str(stride)]={'tau_minus_full':integral(t[ids],opacity[ids])-tau,'delta_tau_minus_full':integral(t[ids],dop[ids])-dtau}
  out[case]=dict(rows=len(t),zbar=[float(a['zbar'][0]),float(a['zbar'][-1])],time_s=[float(t[0]),float(t[-1])],charge_maxabs=charge_error,interpolated_product_commutator_relative=commutator_relative,tau_stored_minus_charge_reconstructed=tau_commutator,finite_difference_maxabs=identity,max_delta_xe=float(np.max(delta)),terminal_delta_xe=float(delta[-1]),max_relative_xe=float(np.max(delta/xe)),tau_sampled=tau,delta_tau_fixed_nH=dtau,relative_delta_tau_fixed_nH=dtau/tau,delta_tau_fixed_rho_same_mu=rho_tau,quadrature_decimation=dec)
  for k,v in {'time_s':t,'zbar':a['zbar'],'delta_xe':delta,'delta_opacity_s':dop,'delta_opacity_fixed_rho_s':dop_rho}.items():arrays[case+'_'+k]=v
 np.savez_compressed(D/'COMPOSITION.npz',**arrays)
 result=dict(status='SCOPED_NUMERICALLY_CHECKED',source=dict(revision=REV,path=FILE,sha256=hashlib.sha256(raw).hexdigest()),f_rei=F0,f_rec=F1,delta_f=F1-F0,constants=dict(c_cm_s=C_CM,sigmaT_cm2=SIGMA_T_CM2,origin='htt_base htt/bass/recombination/reionization.py SI constants, converted tocm'),owner_convention='same YHe=.2454, different mass-ratio convention4 versus3.97153; no physical abundance change inferred',scope='four saved non-tilted AX08 cases only; frozen solved fractions, elapsed baryon proper time from z20 to conditional z4 receiver. Base tau uses charge-consistent nH*xe; separately interpolated stored-ne difference is recorded.1001-row time quadrature is sampled, not a rigorous integral bound.',representation='physics_consumer.py independently linearly interpolates ne,nH,xe in ln a; L(h*x)-L(h)*L(x)=w*(1-w)*(h1-h0)*(x1-x0), so exact source charge need not be a product identity after interpolation',cases=out,npz_sha256=hashlib.sha256((D/'COMPOSITION.npz').read_bytes()).hexdigest())
 (D/'COMPOSITION.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
