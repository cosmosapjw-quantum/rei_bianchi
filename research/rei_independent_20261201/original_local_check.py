from pathlib import Path
import numpy as np,json,hashlib
Q=Path(__file__).resolve().parent
old=json.loads((Q.parent/'r118c4bc_neutral_control'/'THREE_LEVEL.json').read_text())
z=np.load(Q/'C3_CURVES.npz')
def value(name,coord,k,c):
 def v(f):return z[f'{name}_{coord}_{f}_{c}']
 if k=='x_HI':return 1-v('xHII')
 if k=='x_HeI':return 1-v('xHeII')-v('xHeIII')
 return v({'x_HII':'xHII','x_HeII':'xHeII','x_HeIII':'xHeIII','xe_per_H':'xe','temperature_K':'T'}[k])
pairs=[('base_T0','base_T1'),('base_T1','base_T2'),('base_T1','E32_T1'),('E32_T1','E64_T1'),('base_T1','S32_T1'),('E32_T1','E32S32_T1'),('base_T1','A16_T1'),('A16_T1','A32_T1')]
res={}
for l,h in pairs:
 o={}
 for mode in ['fixed_a','fixed_t']:
  o[mode]={}
  for k,q in old['rows'][mode]['observables'].items():
   coord=mode[-1];f=q['floor']
   x=value(l,coord,k,'P')-value(l,coord,k,'Z');y=value(h,coord,k,'P')-value(h,coord,k,'Z')
   d=np.abs(x-y);mask=np.abs(y)>=f;rat=d[mask]/np.abs(y[mask])
   o[mode][k]=dict(floor=f,above_floor=int(mask.sum()),misses=int(np.count_nonzero(rat>=.1)),max_relative=float(max(rat)) if len(rat) else None,max_abs=float(max(d)))
 res[l+'__'+h]=o
for n,v in res.items():print(n,[(m,sum(q['misses'] for q in r.values()),r['x_HII']) for m,r in v.items()])
assert all(r['misses']==0 for k in ['base_T0__base_T1','base_T1__base_T2','E32_T1__E64_T1','base_T1__A16_T1','A16_T1__A32_T1'] for o in res[k].values() for r in o.values())
out=dict(scope='Exact original floor and strict ratio<.1 rule, applied only to 513 new local diagnostic points in each coordinate; not full AX11 gate',original_three_level_sha=hashlib.sha256((Q.parent/'r118c4bc_neutral_control'/'THREE_LEVEL.json').read_bytes()).hexdigest(),pairs=res)
(Q/'LOCAL_GATE.json').write_text(json.dumps(out,indent=2,allow_nan=False))
