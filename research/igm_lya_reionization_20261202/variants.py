"""Evaluate the same evolving Lyα functional on native AX12 conditional variants."""
import json
import numpy as np
from scipy.integrate import cumulative_trapezoid
from receiver import ROOT,history,rates,ray
a0,_,_,n0,*_=history(0)
nh0=np.median(n0*a0**3)
rows={}
with np.load(ROOT/'ax12/fine_states.npz') as f:
    for key in f.files:
        if key not in [v+'_'+g for v in ('BASE','FESC_025','TGAS20K') for g in ('PLUS','ZERO')]:continue
        a,t,x,he2,he3,xe,temp=f[key].T
        q=.01 if key.endswith('PLUS') else 0
        H,s=rates(a,q)
        b=cumulative_trapezoid(s/H,np.log(a),initial=0)
        state=(a,t,b,nh0/a**3,1-x,temp)
        vals=[float(np.exp(-ray(q,mu,200,order=8,history_data=state))[0]) for mu in (0.,1.)]
        rows[key]=dict(T_transverse=vals[0],T_axial=vals[1],axial_minus_transverse=vals[1]-vals[0])
assert rows['FESC_025_PLUS']['T_axial']>rows['BASE_PLUS']['T_axial']
print(json.dumps(rows,indent=2))
(ROOT/'variant_transmission.json').write_text(json.dumps(rows,indent=2)+'\n')
