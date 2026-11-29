"""Actual complete REI material stress, scalar redshift work and covariance audit."""
from pathlib import Path
import numpy as np,json,hashlib
D=Path(__file__).resolve().parent;B=Path.home()/'worktrees/bass-r109-native-20261124/research';U=B/'r118c4u_live_direction';V=B/'r118c4v_material_cone';E=D.parent/'r118c4n_dg_jvp';ld=np.longdouble
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x):return float(np.sqrt(np.sum(abs(x)**2,dtype=ld)))
def rel(x,y):return norm(x-y)/max(norm(y),1e-300)
r=ld(1)/np.sqrt(ld(2));t=ld(1)/np.sqrt(ld(6))
BASIS=np.array([[[r,0,0],[0,-r,0],[0,0,0]],[[-t,0,0],[0,-t,0],[0,0,2*t]],[[0,r,0],[r,0,0],[0,0,0]],[[0,0,r],[0,0,0],[r,0,0]],[[0,0,0],[0,0,r],[0,r,0]]],dtype=ld)
eye=np.eye(3,dtype=ld)
def stf(P):return P-eye*np.trace(P,axis1=-2,axis2=-1)[...,None,None]/3
def tensor(e,prefix):
 x,y,z,a,b,c=[e[prefix+'_'+k] for k in ['Pxx','Pyy','Pzz','Pxy','Pxz','Pyz']]
 return np.stack([x,a,b,a,y,c,b,c,z],axis=-1).reshape(-1,3,3)
def main():
 tags=[0.,-.01,.01,-.003,.003];out=[];arr={};src={};stresses={};state={}
 for p in tags:
  f=U/f'shear{p:+g}_external.csv';h=U/f'shear{p:+g}_history.csv';e=np.genfromtxt(f,names=True,delimiter=',',dtype=ld);v=np.genfromtxt(h,names=True,delimiter=',',dtype=ld);src[str(f)]=sha(f);src[str(h)]=sha(h)
  assert np.array_equal(e['a'],v['a'])
  u=np.log(e['a']);du=np.diff(u);S=np.einsum('ni,ijk->njk',np.stack([v['S'+str(k)] for k in range(5)],axis=1),BASIS)
  prim,cool,dg=[tensor(e,k) for k in ['prim','cool','spec']];rad=prim+cool+dg;P=rad+2*e['thermal'][:,None,None]*eye/3;Urad=e['primary']+e['cool']+e['spec'];tr=np.trace(P,axis1=1,axis2=2);gas=e['thermal'];Ephys=Urad+gas+e['binding']
  rho0=3*ld('299792458')**2*ld('2.1842852410855023e-18')**2/(8*ld(np.pi)*ld('6.67430e-11'));fac=e['nh_m3']*ld('1.602176634e-19')/rho0;native=tensor(e,'owner')
  trace_err=norm(tr-Urad-2*gas);replay=rel(fac[:,None,None]*P,native);assert trace_err<1e-14 and replay<1e-12
  # Per-H redshift work rates: -dU/deta=U+Sigma:P on fixed stock.
  aniso=np.einsum('nij,nij->n',S,stf(rad));rate=Urad+aniso;trap=lambda x:np.sum(du*(x[:-1]+x[1:])/2)
  actual=e['photon_work'][-1]+e['secondary_work'][-1]-e['photon_work'][0]-e['secondary_work'][0];actual_T=e['thermal_work'][-1]-e['thermal_work'][0]
  work_rad=trap(rate);work_thermal=trap(2*gas);work_aniso=trap(aniso)
  # Signed DG alone may be negative. Only total represented photon pressure is checked.
  eig=np.linalg.eigvalsh(np.asarray(rad,dtype=float));ep=np.linalg.eigvalsh(np.asarray(P,dtype=float))
  row=dict(p=p,trace_error_eV_per_H=trace_err,pressure_replay_relative=replay,physical_energy_min=float(Ephys.min()),photon_pressure_min_eig=float(eig.min()),full_pressure_min_eig=float(ep.min()),terminal_rad_energy=float(Urad[-1]),terminal_thermal_energy=float(gas[-1]),terminal_pressure_stf_norm=norm(stf(P)[-1]),terminal_shear_work=float(aniso[-1]),trapezoid_rad_work=float(work_rad),native_rad_work=float(actual),rad_work_relative=float(abs(work_rad-actual)/max(abs(actual),ld('1e-300'))),trapezoid_thermal_work=float(work_thermal),native_thermal_work=float(actual_T),thermal_work_relative=float(abs(work_thermal-actual_T)/max(abs(actual_T),ld('1e-300'))),trapezoid_aniso_work=float(work_aniso));out.append(row);arr[f'{p:+g}_P']=P;arr[f'{p:+g}_Prad']=rad;arr[f'{p:+g}_S']=S;arr[f'{p:+g}_Urad']=Urad;arr[f'{p:+g}_aniso']=aniso;stresses[p]=P;state[p]=(S,Urad,gas);print(json.dumps(row),flush=True)
 # Actual centered material pressure response, invariants under rotated physical frame.
 rows=[];th=ld('.73');c=np.cos(th);s=np.sin(th);R=np.array([[c,-s,0],[s,c,0],[0,0,1]],dtype=ld);P0=stresses[0.];S0=state[0.][0]
 for ep in [.01,.003]:
  dP=(stresses[ep]-stresses[-ep])/(2*ld(str(ep)));dS=(state[ep][0]-state[-ep][0])/(2*ld(str(ep)));dU=(state[ep][1]-state[-ep][1])/(2*ld(str(ep)));dW=(state[ep][2]-state[-ep][2])/(2*ld(str(ep)));dwork=np.einsum('nij,nij->n',dS,stf(P0))+np.einsum('nij,nij->n',S0,stf(dP))
  T=R@P0@R.T;J=R@dP@R.T;A=R@S0@R.T;dA=R@dS@R.T;dwork_rot=np.einsum('nij,nij->n',dA,stf(T))+np.einsum('nij,nij->n',A,stf(J))
  row=dict(eps=ep,trace_derivative_abs=norm(np.trace(dP,axis1=1,axis2=2)-dU-2*dW),pressure_stf_direction_norm=norm(stf(dP)),shear_work_direction_norm=norm(dwork),scalar_covariance_abs=norm(dwork_rot-dwork),scalar_covariance_relative=rel(dwork_rot,dwork));rows.append(row);arr[f'{ep:g}_dP']=dP;arr[f'{ep:g}_dwork']=dwork;arr[f'{ep:g}_dwork_rot']=dwork_rot;print(json.dumps(row),flush=True)
 # Audit actual source scaling columns (separate from transport evolution).
 m=json.loads((V/'MATERIAL.json').read_text());src[str(V/'MATERIAL.json')]=sha(V/'MATERIAL.json')
 out=dict(trajectories=out,directions=rows,source_probe_trace_max=max(x['trace_identity_abs'] for x in m['rows']),source_hash=src,scope='actual complete REI external pressure components and fixed-stock redshift-work expression; accepted-node trapezoid is a diagnostic not exact substep work, tensor co-rotation algebra not native rotated trajectory; binding includes source energy convention, no DEC claim')
 np.savez_compressed(D/'TOTAL_STRESS.npz',**arr);(D/'TOTAL_STRESS.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
