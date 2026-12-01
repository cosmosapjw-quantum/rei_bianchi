"""Locate first upward x_HII=0.9 crossing in source-qualified sampled histories."""
import event_clock as ec,three_level as tl
from pathlib import Path
import numpy as np,json,math
D=Path(__file__).resolve().parent
def cross(y,x,t=None):
 j=np.flatnonzero((y[:-1]<.9)&(y[1:]>=.9));assert len(j)==1,len(j);i=int(j[0]);f=(.9-y[i])/(y[i+1]-y[i]);o=dict(index=i,fraction=float(f),x_HII_bracket=[float(y[i]),float(y[i+1])],coordinate_bracket=[float(x[i]),float(x[i+1])],coordinate=float((1-f)*x[i]+f*x[i+1]))
 if t is not None:o.update(time_bracket=t[i:i+2].tolist(),time_s=float((1-f)*t[i]+f*t[i+1]))
 return o
def hist(v):
 o=cross(v['x_HII'],np.log(v['a']),v['time_s']);o['a']=math.exp(o['coordinate']);o['a_bracket']=[math.exp(t) for t in o['coordinate_bracket']];o['redshift']=1/o['a']-1
 return o
def main():
 base=ec.load(D/'BASELINE.json')['base'];prefix='research/rei_ax11_t1_wave_20261116';ref=json.loads(tl.gitblob(base,prefix+'/receipts/BASELINE_REUSE.json'));run=ec.load(D/'RUN.json')['rows'];rows={}
 for case in ['ZERO','PLUS']:
  r=next(a for a in run if a['case']==case);f=ec.S/case/'history.csv';assert ec.sha(f)==r['manifest']['history.csv'];v=ec.arrays(f.read_bytes());assert v['x_HII'][0]<.9<v['x_HII'][-1]
  z,info=tl.t1_chain(case);o=dict(T2=hist(v),T1=hist(z),T2_history_sha=ec.sha(f),T1_sources=info,T0={})
  for mode in ['fixed_a','fixed_t']:
   item=ref['tables'][mode];raw=tl.gitblob(ref['source_pin'],item['repo_relative_path']);assert ec.hs(raw)==item['sha256'];t=tl.tab(raw);coord=np.array([float(v['coordinate']) for v in t]);y=np.array([float(v['x_HII_'+case.lower()]) for v in t])
   x=-np.log1p(coord) if mode=='fixed_a' else coord;idx=np.argsort(x);v0=cross(y[idx],x[idx]);v0['table_sha']=item['sha256']
   if mode=='fixed_a':v0['a']=math.exp(v0['coordinate']);v0['a_bracket']=[math.exp(t) for t in v0['coordinate_bracket']]
   else:v0['time_s']=v0['coordinate']
   o['T0'][mode]=v0
  rows[case]=o
 ec.put(D/'MILESTONE.json',dict(threshold=.9,scope='T2 current actual native samples; T1 source-qualified archive chain; T0 original sampled tables only. Linear interpolation in log a and proper time, brackets retained; not exact continuous crossing or terminal acceptance.',rows=rows))
 print({c:{k:(r[k]['a'],r[k]['time_s'],r[k]['a_bracket']) for k in ['T1','T2']} for c,r in rows.items()},flush=True)
if __name__=='__main__':main()
