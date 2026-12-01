"""Check old published evidence and new independent full-history lanes.
Never overwrite original reports, do not turn partial histories into endpoints.
"""
from pathlib import Path
import json,hashlib,gzip,subprocess,math
import numpy as np
from scipy.interpolate import PchipInterpolator
D=Path(__file__).resolve().parent;R=D.parents[1];O=D.parent/'rei_independent_20261201'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def read(p):return json.loads(Path(p).read_text())
def put(p,v):Path(p).write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def git(*a):return subprocess.check_output(['git','-C',str(R),*a],text=True).strip()
def oldcheck():
 c=Path.home()/'rei_independent_20261201_coord';s=[json.loads(l) for l in (c/'STAGES.jsonl').read_text().splitlines()]
 assert [r['stage'] for r in s]==['T1','T2','T3','T4','T5','C1','C2','C3']
 for i,r in enumerate(s):
  assert git('rev-parse',r['head']+'^{tree}')==r['tree'] and r['head']==r['remote']
  if i:assert r['base']==s[i-1]['head']
 c3=read(O/'C3_RESULT.json');assert sha(O/'C3_CURVES.npz')==c3['curve_sha']
 # inspect actual committed full raw gzip bytes and verify old recorded decompressed hashes
 raw={}
 for name,v in c3['trajectory_manifest'].items():
  p=O/name
  if p.suffix!='.gz':p=Path(str(p)+'.gz')
  if not p.exists():continue
  h=hashlib.sha256()
  with gzip.open(p,'rb') as f:
   for b in iter(lambda:f.read(1<<20),b''):h.update(b)
  raw[p.name]=dict(computed=h.hexdigest(),record=v)
 # Record exact structure, verify known recorded raw hashes (rather than guessing field name).
 for name,j in raw.items():
  vals=[v for v in j['record'].values() if isinstance(v,str)] if isinstance(j['record'],dict) else [j['record']]
  assert j['computed'] in vals,(name,j)
 final=read(c/'FINAL_CLOSEOUT.json');assert final['head']==s[-1]['head']
 assert sha(final['archive']['path'])==final['archive']['sha256']
 upstream=read(O/'UPSTREAM.json');n=0
 for j in upstream:
  for f in j['files']:
   p=c/'upstream'/j['code']/f['path']
   if p.exists():assert sha(p)==f['sha256'];n+=1
 return dict(stage_heads=[(x['stage'],x['head']) for x in s],old_backup_sha=final['archive']['sha256'],old_backup_bytes=final['archive']['bytes'],old_raw_trajectories_rechecked=len(raw),old_upstream_cached_files_rechecked=n)
FIELDS={'x_HII':lambda a:a['xHII'],'x_HI':lambda a:1-a['xHII'],'x_HeI':lambda a:1-a['xHeII']-a['xHeIII'],'x_HeII':lambda a:a['xHeII'],'x_HeIII':lambda a:a['xHeIII'],'xe_per_H':lambda a:a['xe'],'temperature_K':lambda a:a['T']}
def main():
 old=oldcheck();rows={};data={}
 build=read(D/'BUILD.json');assert build['exit']==0
 for name,key in [('full_extension.rs','extension_sha'),('full_probe.rs','probe_sha')]:assert sha(D/name)==build[key]
 assert sha(Path.home()/'rei_full_history_20261201_build/target/release/examples/rei_full_history')==build['exe_sha']
 prev=D.parent/'r118c4ba_mixed_controller'
 for d in sorted((D/'runs').iterdir()):
  if not (d/'RECEIPT.json').exists():continue
  j=read(d/'RECEIPT.json');p=d/'RESULT.csv';assert sha(p)==j['raw_sha'];assert sha(d/'RUN.log')==j['log_sha']
  assert sha(prev/f'{j["case"]}_start_config.cfg')==j['cfg_sha'];assert sha(prev/f'{j["case"]}_start_source_identity.txt')==j['identity_sha']
  a=np.genfromtxt(p,names=True,delimiter=',');assert a.ndim==1
  assert len(a)>1 and all(np.all(np.isfinite(a[k])) for k in a.dtype.names)
  assert a['a'][0]==1/21 and a['time_s'][0]==0 and a['xHII'][0]==2e-4 and a['xHeII'][0]==a['xHeIII'][0]==0 and a['T'][0]==8.098143045064857 and a['N'][0]==a['U'][0]==0
  # A repeated output at a rejected attempt is not a second physical step.
  # Preserve raw rows and require identical all physical fields at duplicates.
  dup=np.flatnonzero(np.diff(a['a'])==0);raw_rows=len(a)
  if len(dup):
   assert j['kind']=='nodal' and np.all(a['step'][dup]==a['step'][dup+1])
   for k in a.dtype.names:
    if k not in ('step','rhs','reject','metric'):assert np.array_equal(a[k][dup],a[k][dup+1]),(d,k)
   keep=np.r_[np.diff(a['a'])>0,True]
   assert int(keep.sum())==len(a)-len(dup)
   a=a[keep]
  assert np.all(np.diff(a['a'])>0) and np.all(np.diff(a['time_s'])>0)
  assert np.min(a['xHII'])>=0 and np.max(a['xHII'])<=1 and np.min(a['xHeII'])>=0 and np.min(a['xHeIII'])>=0 and np.max(a['xHeII']+a['xHeIII'])<=1+1e-13
  assert np.min(a['N'])>=0 and np.min(a['U'])>=0 and np.min(a['T'])>0
  assert np.all(abs(a['Nres'])<1e-8*np.maximum(a['sourceN'],1)) and np.all(abs(a['Ures'])<1e-8*np.maximum(a['sourceU'],1))
  if j['exit']==0:
   assert a['a'][-1]==.2;data[d.name]=a
   if j['kind']=='packet':assert len(a)==j['n']+1;assert np.max(a['max_feature_rel'])<=10**(-(j['bins']-20000))+5e-12
  else:assert a['a'][-1]<.2
  rows[d.name]=dict(kind=j['kind'],exit=j['exit'],endpoint=float(a['a'][-1]),samples=len(a),raw_rows=raw_rows,duplicate_rejected_state_records=len(dup),seconds=j['seconds'],rhs=int(a['rhs'][-1]),max_Nres=float(max(abs(a['Nres']))),max_Ures=float(max(abs(a['Ures']))),end_x=float(a['xHII'][-1]),end_T=float(a['T'][-1]),end_xe=float(a['xe'][-1]),end_N=float(a['N'][-1]),end_U=float(a['U'][-1]),end_boundaryN=float(a['boundaryN'][-1]),last_log=(d/'RUN.log').read_text().splitlines()[-1])
  if j['kind']=='packet':
   r=rows[d.name];r['max_packet_count']=int(a['packets'].max());r['max_feature_rel']=float(a['max_feature_rel'].max());r['max_photNres']=float(max(abs(a['photNres'])));r['max_photUres']=float(max(abs(a['photUres'])));r['emitted_per_H']=float(a['sourceN'][-1])
   assert r['max_photNres']<1e-8 and r['max_photUres']<1e-7
   r['z50']=float(1/np.interp(.5,a['xHII'],a['a'])-1)
   # exact same-slice scalar tau using stored x_e(a) and physical density-fixed background
   # integrate directly on physical proper-time nodes, no direction-dependent slice assumption.
   r['tau_z20_to4']=float(np.trapezoid(2.99792458e10*6.6524587321e-25*1.8981984532788196e-7*a['xe']/a['a']**3,a['time_s']))
 assert sum(r['kind']=='packet' and r['exit']==0 for r in rows.values())==12
 # AX11 floors are unchanged and tested on original common query coordinates only.
 q=D.parent/'r118c4bc_neutral_control'/'THREE_LEVEL.json';g=read(q);z=np.load(q.with_suffix('.npz'))
 names=['packet_1024_S16_B20006','packet_4096_S16_B20006','packet_4096_S32_B20006','packet_8192_S32_B20006','packet_4096_S32_B20007','packet_4096_S0_B20006']
 pairs=[(0,1,'time_1024_to4096_S16'),(1,2,'source16_to32_N4096'),(2,3,'time_4096_to8192_S32'),(2,4,'compression_1e-6_to1e-7'),(5,1,'projected_to_cell_mean_source'),(-1,3,'original_T2_vs_packet8192')]
 result={};curves={}
 for co in ['fixed_a','fixed_t']:
  col='a' if co=='fixed_a' else 'time_s';grid=z[co+'_coordinate'];curves[co]=grid
  for k,f in FIELDS.items():
   for i,n in enumerate(names):
    a,b=data['ZERO_'+n],data['PLUS_'+n]
    assert grid[0]>=max(a[col][0],b[col][0]) and grid[-1]<=min(a[col][-1],b[col][-1])
    vz=PchipInterpolator(a[col],f(a))(grid);vp=PchipInterpolator(b[col],f(b))(grid)
    rr=vp-vz;rl=np.interp(grid,b[col],f(b))-np.interp(grid,a[col],f(a))
    curves[f'{co}_{k}_{i}_R']=rr;curves[f'{co}_{k}_{i}_Z']=vz;curves[f'{co}_{k}_{i}_P']=vp;curves[f'{co}_{k}_{i}_linear']=rl
   curves[f'{co}_{k}_old_R']=z[co+'_'+k+'_T2_PLUS']-z[co+'_'+k+'_T2_ZERO']
  if all(k in data for k in ['ZERO_nodal_32_S32_B0','PLUS_nodal_32_S32_B0']):
   a,b=data['ZERO_nodal_32_S32_B0'],data['PLUS_nodal_32_S32_B0']
   nr={}
   for k,f in FIELDS.items():
    v=PchipInterpolator(b[col],f(b))(grid)-PchipInterpolator(a[col],f(a))(grid)
    r=curves[f'{co}_{k}_3_R'];diff=abs(v-r);floor=g['rows'][co]['observables'][k]['floor'];mask=abs(r)>=floor
    nr[k]=dict(floor=floor,above_floor=int(mask.sum()),miss=int(np.count_nonzero(mask&(diff>=.1*abs(r)))),max_abs=float(diff.max()),max_rel_above=float(np.max(diff[mask]/abs(r[mask]))) if mask.any() else None)
   result.setdefault('nodal_E32S32_vs_packet8192',{})[co]=dict(total_misses=sum(v['miss'] for v in nr.values()),total_above=sum(v['above_floor'] for v in nr.values()),fields=nr)
  for i,j,tag in pairs:
   rr={}
   for k in FIELDS:
    r=curves[f'{co}_{k}_{j}_R'];v=curves[f'{co}_{k}_{i}_R'] if i>=0 else curves[f'{co}_{k}_old_R']
    diff=abs(v-r);floor=g['rows'][co]['observables'][k]['floor'];mask=abs(r)>=floor
    linear=curves[f'{co}_{k}_{j}_linear'];d=abs(r-linear)
    rr[k]=dict(floor=floor,above_floor=int(mask.sum()),miss=int(np.count_nonzero(mask&(diff>=.1*abs(r)))),max_abs=float(diff.max()),max_rel_above=float(np.max(diff[mask]/abs(r[mask]))) if mask.any() else None,ref_max_interp_delta=float(d.max()))
   result.setdefault(tag,{})[co]=dict(total_misses=sum(v['miss'] for v in rr.values()),total_above=sum(v['above_floor'] for v in rr.values()),fields=rr)
 np.savez_compressed(D/'PAIRED_CURVES.npz',**curves)
 classical=read(D/'CLASSICAL_COUNTS.json');assert sha(D/'CLASSICAL_COUNTS.npz')==classical['raw_sha'];assert len(classical['rows'])==12
 summary=dict(scope='all packet histories start from same original gas and zero radiation; matched original AX11 query subset, not original node admission. partial nodal runs censored, no equal-error timing claim.',old=old,rows=rows,paired=result,curve_sha=sha(D/'PAIRED_CURVES.npz'),classical=classical['rows'],original_gate_sha=sha(q))
 put(D/'RESULT.json',summary)
 for k,v in result.items():print(k,[(co,x['total_misses'],x['total_above'],x['fields']['x_HII']['max_abs']) for co,x in v.items()])
 print('old recheck',old);print('completed',sum(r['exit']==0 for r in rows.values()),'censored',sum(r['exit']!=0 for r in rows.values()),flush=True)
if __name__=='__main__':main()
