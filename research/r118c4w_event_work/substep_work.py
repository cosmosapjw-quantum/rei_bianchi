"""Actual accepted native substep energy work, exclude full trial and unaccepted outer midpoint."""
from pathlib import Path
import numpy as np,json,hashlib
D=Path(__file__).resolve().parent;B=Path.home()/'worktrees/bass-r109-native-20261124/research/r118c4w_advance_dual';E=D.parent/'r118c4n_dg_jvp';ld=np.longdouble
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x):return float(np.sqrt(np.sum(abs(x)**2,dtype=ld)))
def rel(a,b):return norm(a-b)/max(norm(b),1e-300)
def main():
 # Native call order: 2 outer calls per step. Each call has full/first/fine chemistry, only first/fine accepted.
 lines=(B/'NATIVE.log').read_text().splitlines();records={};pending=[];role=None;sec=[];dg=[]
 for l in lines:
  if l.startswith('PROBE,base,'):break
  if l.startswith('C4W_TRIAL,'):role=l.split(',')[1]
  if l.startswith('C4W_PRIM,') or l.startswith('C4W_THERM,'):
   k,*v=l.split(',');pending.append((role,k,np.array(v,dtype=ld)))
  if l.startswith('C4W_SEC,'):sec.append(np.array(l.split(',')[1:],dtype=ld))
  if l.startswith('C4W_DG,'):dg.append(np.array(l.split(',')[1:],dtype=ld))
  if l.startswith('C4M_ADVANCE,'):
   a=np.array(l.split(',')[1:],dtype=ld);call=int(a[0]);records[call]=(pending,sec,dg,a);pending=[];sec=[];dg=[]
 assert sorted(records)==list(range(1,9)),sorted(records)
 ext=np.genfromtxt(E/'base_external.csv',names=True,delimiter=',',dtype=ld);assert len(ext)==5
 rows=[];arr={};accepted=[2,4,6,8];tot=np.zeros(4,dtype=ld);stable_tot=np.zeros(2,dtype=ld)
 for i,call in enumerate(accepted,1):
  raw,sec,dg,a=records[call];p=np.stack([z for role,k,z in raw if role in ['first','fine'] and k=='C4W_PRIM']);t=np.stack([z for role,k,z in raw if role in ['first','fine'] and k=='C4W_THERM']);s=np.stack(sec);d=np.stack(dg[:2])
  assert p.shape==(4,6) and t.shape==(4,6) and s.shape==(2,14) and d.shape==(2,9)
  # SEC call,a0,am,a1,c,q,cool0,cool1,dg0,dg1,wc,ws,work0,work1
  wp=p[:,4].sum();wt=t[:,4].sum();wc=s[:,10].sum();wd=s[:,11].sum();val=np.array([wp,wt,wc,wd]);tot+=val;stable_tot+=np.array([p[:,5].sum(),t[:,5].sum()])
  dp=ext['photon_work'][i]-ext['photon_work'][i-1];dt=ext['thermal_work'][i]-ext['thermal_work'][i-1];ds=ext['secondary_work'][i]-ext['secondary_work'][i-1]
  cool_res=s[:,7]-s[:,6]+s[:,10]-s[:,4];dg_res=s[:,9]-s[:,8]+s[:,11]-s[:,5];dg_work=(d[:,4]-d[:,5])+(d[:,6]-d[:,7]);dres=dg_work-s[:,11];assert np.max(abs(cool_res))<1e-14 and np.max(abs(dg_res))<1e-14
  row=dict(step=i,call=call,primary_maps=len(p),secondary_substeps=len(s),native_photon=float(dp),substep_photon=float(wp),photon_abs=float(abs(wp-dp)),native_thermal=float(dt),substep_thermal=float(wt),thermal_abs=float(abs(wt-dt)),native_secondary=float(ds),substep_secondary=float(wc+wd),secondary_abs=float(abs(wc+wd-ds)),primary_stable_gap=float(abs(p[:,5].sum()-wp)),thermal_stable_gap=float(abs(t[:,5].sum()-wt)),cool_birth_residual=float(np.max(abs(cool_res))),dg_birth_residual=float(np.max(abs(dg_res))),dg_midpoint_work_gap=float(np.max(abs(dres))));rows.append(row);arr[f'{i}_primary']=p;arr[f'{i}_thermal']=t;arr[f'{i}_secondary']=s;arr[f'{i}_dg']=d;print(json.dumps(row),flush=True)
 native=np.array([ext['photon_work'][-1]-ext['photon_work'][0],ext['thermal_work'][-1]-ext['thermal_work'][0],ext['secondary_work'][-1]-ext['secondary_work'][0]])
 # Direct redshift-work integral from actual substeps, including births as changes in stock at midpoint.
 reconstructed=np.array([tot[0],tot[1],tot[2]+tot[3]]);arr['native']=native;arr['substep']=reconstructed;arr['stable_primary_thermal']=stable_tot;arr['cool_dg']=tot[2:]
 out=dict(rows=rows,accepted_calls=accepted,primary_geometry_maps=16,secondary_substeps=8,work_native=native.astype(float).tolist(),work_substep=reconstructed.astype(float).tolist(),absolute_gaps=np.asarray(abs(native-reconstructed),float).tolist(),relative_gaps=np.asarray(abs(native-reconstructed)/np.maximum(abs(native),ld('1e-300')),float).tolist(),stable_primary_thermal=stable_tot.astype(float).tolist(),stable_relative_gap=np.asarray(abs(stable_tot-native[:2])/abs(native[:2]),float).tolist(),source_sha=sha(B/'NATIVE.log'),driver_sha=sha(B/'instrumented_driver.rs'),base_sha=sha(E/'base_external.csv'),scope='actual native first/fine substep work and birth accounting, accepted outer full intervals only; stable primary per-cell dot of scale differences and exact thermal expm1; no arbitrary rotated full trajectory or tiny feedback certification')
 np.savez_compressed(D/'WORK.npz',**arr);(D/'WORK.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
