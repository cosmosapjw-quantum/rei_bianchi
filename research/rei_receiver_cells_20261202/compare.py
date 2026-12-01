from pathlib import Path
import json,hashlib,numpy as np
from scipy.interpolate import PchipInterpolator as P
D=Path(__file__).resolve().parent;W=D.parents[1]
R=W/'research/rei_rust_integrated_20261202/reference'
gate=json.loads((R/'THREE_LEVEL.json').read_text());q=np.load(R/'THREE_LEVEL.npz')
fields={'x_HII':lambda a:a['xHII'],'x_HI':lambda a:1-a['xHII'],'x_HeI':lambda a:1-a['xHeII']-a['xHeIII'],'x_HeII':lambda a:a['xHeII'],'x_HeIII':lambda a:a['xHeIII'],'xe_per_H':lambda a:a['xe'],'temperature_K':lambda a:a['T']}
data={};runs={}
for f in sorted(D.glob('*_C*.csv')):
 if not f.name.startswith(('ZERO_','PLUS_','HALF_','MINUS_','SAMEH_')):continue
 code=int(f.with_suffix('.exit').read_text());a=np.genfromtxt(f,names=True,delimiter=',',ndmin=1)
 if len(a)==0:continue
 assert np.all(np.isfinite([a[k] for k in a.dtype.names])),f
 assert np.all(np.diff(a['a'])>0) and np.all(np.diff(a['time_s'])>0)
 assert np.all((a['xHII']>=0)&(a['xHII']<=1)) and np.all(a['xHeII']>=0) and np.all(a['xHeIII']>=0) and np.all(a['xHeII']+a['xHeIII']<=1+1e-13)
 assert np.all(a['T']>0) and np.all(a['N']>=0) and np.all(a['U']>=0)
 assert np.max(a['maxRoot'])<=1e-13
 assert np.all(abs(a['Nres'])<1e-8*np.maximum(a['sourceN'],1)) and np.all(abs(a['Ures'])<1e-8*np.maximum(a['sourceU'],1)) and np.all(abs(a['photUres'])<1e-8*np.maximum(a['sourceU'],1))
 runs[f.stem]=dict(exit=code,steps=len(a)-1,T_end=float(a['T'][-1]),x_end=float(a['xHII'][-1]),z50=float(1/np.interp(.5,a['xHII'],a['a'])-1) if a['xHII'][-1]>.5 else None,tau=float(a['tau_interval'][-1]),max_nodes=int(a['maxNodes'][-1]),fallback=int(a['fallback'][-1]),max_remap=float(a['maxRemap'][-1]),max_receiver_jump=float(a['maxReceiverJump'][-1]),max_ledger=[float(max(abs(a[x]))) for x in ['Nres','Ures','photUres']],max_source=float(max(a['maxSource'])),rhs=int(a['rhs'][-1]),sha=hashlib.sha256(f.read_bytes()).hexdigest())
 if code==0:
  assert a['a'][-1]==.2;data[f.stem]=a
for c in ['ZERO','PLUS']:data[c+'_OLD_PACKET']=np.genfromtxt(R/f'{c}_OLD_PACKET.csv',names=True,delimiter=',')
tags=sorted(k[5:] for k in data if k.startswith('ZERO_') and 'PLUS_'+k[5:] in data)
pairs={}
for i,t in enumerate(tags):
 for v in tags[i+1:]:
  out={}
  for coord,col in [('fixed_a','a'),('fixed_t','time_s')]:
   g=q[coord+'_coordinate'];rows={}
   for name,f in fields.items():
    def delta(s):
     a,b=data['ZERO_'+s],data['PLUS_'+s];return P(b[col],f(b))(g)-P(a[col],f(a))(g)
    a,b=delta(t),delta(v);floor=gate['rows'][coord]['observables'][name]['floor'];active=abs(b)>=floor
    d=abs(a-b);rat=d[active]/abs(b[active])
    rows[name]=dict(active=int(active.sum()),miss=int(np.sum(rat>=.1)),max_abs=float(max(d)),max_relative=float(max(rat)) if len(rat) else None)
   out[coord]=dict(miss=sum(r['miss'] for r in rows.values()),active=sum(r['active'] for r in rows.values()),fields=rows)
  pairs[t+'__'+v]=out
print('runs',len(runs), 'complete',len(data)-2)
for k,v in pairs.items(): print(k, [(a,b['miss'],b['active']) for a,b in v.items()])
(D/'CELL_RESULTS.json').write_text(json.dumps(dict(runs=runs,pairs=pairs),indent=2)+'\n')
