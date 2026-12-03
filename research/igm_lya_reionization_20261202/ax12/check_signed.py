"""Check common-grid variant effects and signed shear responses against AXBI receiver floors."""
from pathlib import Path
import numpy as np
import json
from scipy.interpolate import PchipInterpolator
def data(path):
 d=np.genfromtxt(path,delimiter=',',names=True); x,y,z=[d[f] for f in ['xHII','xHeII','xHeIII']]
 return d,np.array([x,1-x,1-y-z,y,z,d['xe'],d['T']])
q=np.genfromtxt('research/rei_receiver_cells_20261202/queries.csv',delimiter=',',names=True)
source=['BASE','FESC_025','TGAS20K']
fields=['x_HII','x_HI','x_HeI','x_HeII','x_HeIII','xe_per_H','temperature_K']
floors=[1e-7]*5+[1.243904055128545e-7,0.01]
sample={};provider_T={}
for n in (256,512):
 for v in source:
  for s in ['ZERO','PLUS']:
   d,y=data(f'{v}_{s}_{n}_{16*n}.csv'); provider_T[f'{n}_{v}_{s}']=[float(d['T'].min()),float(d['T'].max())]
   for c in q.dtype.names: sample[n,v,s,c]=PchipInterpolator(d[c],y,axis=1,extrapolate=False)(q[c])
metrics={'temperatures_K':provider_T}
for c in q.dtype.names:
 metrics[c]={}
 for v in source:
  metrics[c][v]={}
  for signal in (['shear'] if v=='BASE' else ['shear','source_or_IC_ZERO','source_or_IC_PLUS','interaction']):
   vals=[]
   for n in [256,512]:
    zero,plus=sample[n,v,'ZERO',c],sample[n,v,'PLUS',c]
    b0,bp=sample[n,'BASE','ZERO',c],sample[n,'BASE','PLUS',c]
    vals.append({'shear':plus-zero,'source_or_IC_ZERO':zero-b0,'source_or_IC_PLUS':plus-bp,'interaction':(plus-zero)-(bp-b0)}[signal])
   metrics[c][v][signal]={}
   for i,(name,lo) in enumerate(zip(fields,floors)):
    d=vals[1][i]; error=abs(d-vals[0][i]); active=abs(d)>=lo
    ratio=error[active]/abs(d[active])
    metrics[c][v][signal][name]={'floor':lo,'active':int(active.sum()),'miss':int((ratio>=.1).sum()),'max_abs_signal':float(max(abs(d))),'max_abs_grid_change':float(error.max()),'inactive_max_abs_grid_change':float(np.max(error[~active],initial=0.0))}
Path('signed_checks.json').write_text(json.dumps(metrics,indent=2))
