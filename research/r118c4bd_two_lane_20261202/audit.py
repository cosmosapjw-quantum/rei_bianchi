import hashlib,json,numpy as np
from pathlib import Path
D=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for v in json.loads((D/'optical_inputs/SOURCE.json').read_text()):
 assert sha(Path(v['source']))==v['sha256'] and sha(D/'optical_inputs'/f"{v['case']}.csv")==v['output_sha256']
n=0;worst=[0.,0.,0.];m=0
for c in ['ZERO','PLUS']:
 for k in ['seed.csv','seed_state.txt']:assert sha(D/f'window_{c}'/k)==sha(D/f'window_fine_{c}'/k)
 for dr in [D/f'window_{c}',D/f'window_fine_{c}']:
  for p in dr.glob('w*.csv'):
   assert p.with_suffix('.status').read_text().strip()=='Ok(())'
   a=np.genfromtxt(p,delimiter=',',names=True);assert np.isfinite(a.view(float)).all() and np.all(np.diff(a['a'])>0)
   assert len(a)==int(p.stem.split('_')[0][1:])+1
   for i,k in enumerate(['Nres','Ures','photUres']):worst[i]=max(worst[i],float(max(abs(a[k]))))
   m=max(m,int(max(a['packets'])));n+=1
o=json.loads((D/'C8_NUMERIC.json').read_text())['pairs']['w64_s2_c0__w128_s1_c0']
a={k:dict(queries=v['queries'],active=sum(q['active'] for q in v['fields'].values()),misses=v['misses'],max_active_ratio=max(q['max_active_ratio'] for q in v['fields'].values())) for k,v in o.items()}
z=dict(complete_lanes=n,maximum_ledger_residual=worst,max_packets=m,local_signed_gate=a)
(D/'C9_AUDIT.json').write_text(json.dumps(z,indent=2)+'\n');print(z)
