"""Reproduce original AX11 subset comparisons; no acceptance threshold changes."""
from pathlib import Path
import json, hashlib, numpy as np
from scipy.interpolate import PchipInterpolator
D=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return np.genfromtxt(p,delimiter=',',names=True)
fields={'x_HII':lambda a:a['xHII'],'x_HI':lambda a:1-a['xHII'],'x_HeI':lambda a:1-a['xHeII']-a['xHeIII'],'x_HeII':lambda a:a['xHeII'],'x_HeIII':lambda a:a['xHeIII'],'xe_per_H':lambda a:a['xe'],'temperature_K':lambda a:a['T']}
data={};runs={}
for p in sorted(D.glob('*.exit')):
 name=p.stem;rc=int(p.read_text());f=p.with_suffix('.csv')
 if name.startswith('TEST_'):continue
 a=read(f);a=np.atleast_1d(a)
 if not len(a):continue
 assert all(np.isfinite(a[k]).all() for k in a.dtype.names),name
 assert np.all(np.diff(a['a'])>0) and np.all(np.diff(a['time_s'])>0),name
 assert np.all((0<=a['xHII'])&(a['xHII']<=1)) and np.all(a['xHeII']>=0) and np.all(a['xHeIII']>=0) and np.all(a['xHeII']+a['xHeIII']<=1+1e-13),name
 assert np.all(a['T']>0) and np.all(a['N']>=0) and np.all(a['U']>=0),name
 assert a['a'][0]==1/21 and a['xHII'][0]==.0002 and a['T'][0]==8.098143045064857 and a['N'][0]==a['U'][0]==0,name
 assert np.all(abs(a['Nres'])<1e-8*np.maximum(a['sourceN'],1)) and np.all(abs(a['Ures'])<1e-8*np.maximum(a['sourceU'],1)) and np.all(abs(a['photUres'])<1e-8*np.maximum(a['sourceU'],1)),name
 assert np.all(abs(a['maxRoot'])<=1e-13),name
 if rc==0:
  assert a['a'][-1]==.2,name
  n=int(name.split('_T')[1].split('_')[0]);assert len(a)==n+1,(name,len(a),n)
  data[name]=a
 else:assert a['a'][-1]<.2,name
 r=dict(exit=rc,steps=len(a)-1,sha256=sha(f),log_sha256=sha(p.with_suffix('.log')),a_end=float(a['a'][-1]),T_end=float(a['T'][-1]),xe_end=float(a['xe'][-1]),x_end=float(a['xHII'][-1]),N_end=float(a['N'][-1]),tau=float(a['tau_interval'][-1]),rhs=int(a['rhs'][-1]),max_Nres=float(abs(a['Nres']).max()),max_Ures=float(abs(a['Ures']).max()),max_photUres=float(abs(a['photUres']).max()),max_memory=float(a['memoryErr'].max()),max_tau=float(a['maxTau'].max()),crossings=int(a['crossings'][-1]),z50=float(1/np.interp(.5,a['xHII'],a['a'])-1) if a['xHII'][-1]>=.5 else None)
 if 'maxPackets' in a.dtype.names:r.update(max_packets=int(a['maxPackets'].max()),max_compression=float(a['compressionErr'].max()))
 runs[name]=r
# Preserve first pilot refusal separately (original pilot has no .exit file).
pilot=read(D/'PILOT_ZERO.csv')
runs['PILOT_ZERO']=dict(exit='NEWTON_CAP',steps=len(pilot)-1,a_end=float(pilot['a'][-1]),sha256=sha(D/'PILOT_ZERO.csv'))
for c in ['ZERO','PLUS']:data[c+'_OLD_PACKET']=read(D/'reference'/f'{c}_OLD_PACKET.csv')
gate=json.loads((D/'reference/THREE_LEVEL.json').read_text())
q=np.load(D/'reference/THREE_LEVEL.npz')
tags=sorted(n[5:] for n in data if n.startswith('ZERO_') and 'PLUS_'+n[5:] in data)
pairs=[
('Q256_M8_S32_T4096_A1_P1','Q512_M8_S32_T4096_A1_P1','fixed_q_resolution_low'),
('Q1024_M8_S32_T8192_A1_P2','Q2048_M8_S32_T8192_A1_P2','fixed_q_resolution_high'),
('Q1024_M8_S32_T8192_A1_P1','Q1024_M8_S32_T8192_A1_P2','fixed_q_source_projection'),
('COHORT_B64_M8_S32_T2048_A1_E5','COHORT_B64_M8_S32_T4096_A1_E5','cohort_time_2048_4096'),
('COHORT_B64_M8_S32_T4096_A1_E5','COHORT_B64_M8_S32_T8192_A1_E5','cohort_time_4096_8192'),
('COHORT_B64_M8_S32_T8192_A1_E5','COHORT_B64_M8_S32_T8192_A1_E7','cohort_compression_E5_E7'),
('COHORT_B64_M8_S32_T8192_A1_E7','COHORT_B128_M8_S32_T8192_A1_E8','cohort_joint_bins_tolerance'),
('COHORT_B128_M8_S32_T8192_A1_E8','COHORT_B128_M8_S64_T8192_A1_E8','cohort_source_32_64'),
('COHORT_B128_M8_S32_T8192_A1_E8','COHORT_B128_M8_S32_T8192_A2_E8','cohort_source_age'),
('OLD_PACKET','COHORT_B128_M8_S32_T8192_A2_E8','previous_packet_vs_cohort'),
('COHORT_B128_M8_S32_T8192_A2_E8','COHORT_B128_M8_S32_T16384_A2_E8','cohort_time_fine'),
('COHORT_B128_M8_S32_T8192_A2_E8','COHORT_B256_M8_S32_T8192_A2_E9','cohort_compression_fine'),
('COHORT_B128_M8_S32_T8192_A2_E8','COHORT_B128_M16_S32_T8192_A2_E8','cohort_angle'),
]
pairs=[x for x in pairs if x[0] in tags and x[1] in tags]
res={};curves={}
for co in ['fixed_a','fixed_t']:
 col='a' if co=='fixed_a' else 'time_s';grid=q[co+'_coordinate'];curves[co]=grid
 for tag in tags:
  a,b=data['ZERO_'+tag],data['PLUS_'+tag]
  assert grid.min()>=max(a[col][0],b[col][0]) and grid.max()<=min(a[col][-1],b[col][-1])
  for k,f in fields.items():
   z=PchipInterpolator(a[col],f(a))(grid);p=PchipInterpolator(b[col],f(b))(grid)
   curves[f'{co}_{k}_{tag}']=p-z
 for a,b,tag in pairs:
  r={}
  for k,f in fields.items():
   v=curves[f'{co}_{k}_{a}'];ref=curves[f'{co}_{k}_{b}'];floor=gate['rows'][co]['observables'][k]['floor'];mask=abs(ref)>=floor;d=abs(v-ref)
   r[k]=dict(above=int(mask.sum()),miss=int((mask&(d>=.1*abs(ref))).sum()),max_abs=float(d.max()),max_rel=float((d[mask]/abs(ref[mask])).max()) if mask.any() else None)
  res.setdefault(tag,{})[co]=dict(misses=sum(x['miss'] for x in r.values()),above=sum(x['above'] for x in r.values()),fields=r)
geo={}
for tag in tags:
 a,b=data['ZERO_'+tag],data['PLUS_'+tag];mask=(a['xHII']>=.01)&(a['xHII']<=.95)
 p=PchipInterpolator(b['a'],b['xHII'])(a['a'])
 g=dict(max_transition_dx=float(abs(p[mask]-a['xHII'][mask]).max()),end_dt=float(b['time_s'][-1]-a['time_s'][-1]))
 for c in ['SAMEH','MINUS','HALF']:
  if c+'_'+tag in data:
   z=PchipInterpolator(data[c+'_'+tag]['a'],data[c+'_'+tag]['xHII'])(a['a'])
   g[c+'_max_transition_dx']=float(abs(z[mask]-a['xHII'][mask]).max())
   if c=='MINUS':g['odd_max']=float(abs((p[mask]-z[mask])/2).max())
   if c=='HALF':g['quarter_mismatch']=float(abs(z[mask]-a['xHII'][mask]-(p[mask]-a['xHII'][mask])*.25).max())
 geo[tag]=g
np.savez_compressed(D/'PAIRED_CURVES.npz',**curves)
out=dict(scope='original 611 common query points; PCHIP; numerical diagnostics, not production admission',runs=runs,pairs=res,geometry=geo,reference={p.name:sha(p) for p in (D/'reference').iterdir()},curve_sha=sha(D/'PAIRED_CURVES.npz'))
(D/'RESULT.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print('completed',sum(r['exit']==0 for r in runs.values()),'refused',sum(r['exit']!=0 for r in runs.values()))
for k,v in res.items():print(k,[(c,r['misses'],r['above']) for c,r in v.items()])
for k,v in geo.items():print('geometry',k,v)
