from pathlib import Path
import json,numpy as np
from scipy.interpolate import PchipInterpolator as P
D=Path(__file__).parent
I=Path.home()/'worktrees/rei-rust-integrated-20261202/research/rei_rust_integrated_20261202'
g=json.loads((I/'reference/THREE_LEVEL.json').read_text());q=np.load(I/'reference/THREE_LEVEL.npz')
fields={'x_HII':lambda r:r['xHII'],'x_HI':lambda r:1-r['xHII'],'x_HeI':lambda r:1-r['xHeII']-r['xHeIII'],'x_HeII':lambda r:r['xHeII'],'x_HeIII':lambda r:r['xHeIII'],'xe_per_H':lambda r:r['xe'],'temperature_K':lambda r:r['T']}
r={}
for p in sorted((D/'window_ZERO').glob('w*.csv')):
 v=p.name;r[p.stem]=[np.genfromtxt(D/f'window_{c}'/v,delimiter=',',names=True) for c in ['ZERO','PLUS']]
 for c in ['ZERO','PLUS']:assert (D/f'window_{c}'/p.with_suffix('.status').name).read_text().strip()=='Ok(())'
for c in ['ZERO','PLUS']:
 for name in ['seed.csv','seed_state.txt']:
  assert (D/f'window_{c}'/name).read_bytes()==(D/f'window_fine_{c}'/name).read_bytes()
 assert (D/f'window_fine_{c}'/'w128_s1_c0.status').read_text().strip()=='Ok(())'
r['w128_s1_c0']=[np.genfromtxt(D/f'window_fine_{c}'/'w128_s1_c0.csv',delimiter=',',names=True) for c in ['ZERO','PLUS']]
for ci in [0,1]:
 z=r['w64_s2_c0'][ci]
 for a in r.values():
  for k in z.dtype.names:assert a[ci][k][0]==z[k][0]
out={'lanes':{},'pairs':{},'optical':{}}
for k,(x,y) in r.items():
 out['lanes'][k]=dict(steps=len(x)-1,endpoint={f:float(v(y)[-1]-v(x)[-1]) for f,v in fields.items()},max_packets=[int(max(x['packets'])),int(max(y['packets']))],ledger_max=[float(max(np.max(abs(v[j])) for v in [x,y])) for j in ['Nres','Ures','photUres']],rhs=[int(x['rhs'][-1]),int(y['rhs'][-1])])
for a,b in [('w16_s2_c0','w32_s2_c0'),('w32_s2_c0','w64_s2_c0'),('w32_s1_c0','w32_s2_c0'),('w32_s2_c0','w32_s4_c0'),('w32_s2_c1','w32_s2_c0'),('w64_s2_c1','w64_s2_c0'),('w64_s2_c0','w128_s1_c0')]:
 row={}
 for tag,key in [('fixed_a','a'),('fixed_t','time_s')]:
  coord=q[tag+'_coordinate'];p=r[a]+r[b];lo=max(v[key][0] for v in p);hi=min(v[key][-1] for v in p)
  coord=coord[(coord>=lo)&(coord<=hi)]
  def calc(t,f):return P(t[1][key],f(t[1]))(coord)-P(t[0][key],f(t[0]))(coord)
  res={}
  for name,f in fields.items():
   aa=calc(r[a],f);bb=calc(r[b],f);floor=g['rows'][tag]['observables'][name]['floor'];active=abs(bb)>=floor
   ratio=abs(aa-bb)/np.maximum(abs(bb),floor)
   res[name]=dict(active=int(active.sum()),miss=int(np.sum(active&(ratio>=.1))),max_abs=float(max(abs(aa-bb),default=0.)),max_active_ratio=float(max(ratio[active],default=0.)))
  row[tag]=dict(queries=len(coord),fields=res,misses=sum(v['miss'] for v in res.values()))
 out['pairs'][a+'__'+b]=row
for p in sorted(D.glob('OPTICAL_*.csv')):
 a=np.genfromtxt(p,delimiter=',',names=True);out['optical'][p.stem]=[dict(z=float(v['z']),mono=float(v['monopole']),quad=float(v['quadrupole']),l4=float(v['hexadecapole']),lin=float(v['linear_quad']),root=float(v['max_root']),ledger=float(v['max_ledger_difference'])) for v in a[a['quad_n']==64]]
(D/'C8_NUMERIC.json').write_text(json.dumps(out,indent=2)+'\n')
print({k:{t:(z['queries'],z['misses']) for t,z in v.items()} for k,v in out['pairs'].items()})
