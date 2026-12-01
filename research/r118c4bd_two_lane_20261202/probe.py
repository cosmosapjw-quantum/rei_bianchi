import json,numpy as np
from pathlib import Path
from scipy.interpolate import PchipInterpolator
from numpy.polynomial.legendre import leggauss
D=Path(__file__).parent;I=Path.home()/'worktrees/rei-rust-integrated-20261202/research/rei_rust_integrated_20261202'
# Actual prior numerical disagreement: use same queries/floors as existing audit.
g=json.loads((I/'reference/THREE_LEVEL.json').read_text());z=np.load(I/'reference/THREE_LEVEL.npz')
p={};fields={'x_HII':lambda r:r['xHII'],'x_HI':lambda r:1-r['xHII'],'x_HeI':lambda r:1-r['xHeII']-r['xHeIII'],'x_HeII':lambda r:r['xHeII'],'x_HeIII':lambda r:r['xHeIII'],'xe_per_H':lambda r:r['xe'],'temperature_K':lambda r:r['T']}
for tag in ['COHORT_B128_M8_S32_T8192_A2_E8','COHORT_B128_M8_S32_T16384_A2_E8']:
 p[tag]=[np.genfromtxt(I/f'{c}_{tag}.csv',delimiter=',',names=True) for c in ['ZERO','PLUS']]
q=z['fixed_a_coordinate'];miss=np.zeros(len(q),int)
for k,f in fields.items():
 a,b=[PchipInterpolator(v[0]['a'],f(v[0]))(q)*-1+PchipInterpolator(v[1]['a'],f(v[1]))(q) for v in p.values()]
 miss+=(abs(b)>=g['rows']['fixed_a']['observables'][k]['floor'])&(abs(a-b)>=.1*abs(b))
# Choose high-a late interval of max observed misses, use bounded common window around it.
mask=q>.16;i=int(np.argmax(np.where(mask,miss,-1)));a=float(q[i])
mu,w=leggauss(32)
bb=-.003;rr=2.0;d=lambda u,m: np.sqrt(np.exp(2*bb)*(1-m*m)+np.exp(-4*bb)*m*m)
du=np.log(d(0,mu));P2=(3*mu*mu-1)/2
coef=2.5*np.dot(w,du*P2)
o=dict(fixed_a_misses=int(miss.sum()),late_max=int(miss[i]),late_a=a,late_query_count=int(np.sum(mask)),proposed_start=max(.16,a*np.exp(-.002)),proposed_end=min(.2,a*np.exp(.002)),toy_delta_b=bb,toy_du2=float(coef),linear_du2=-2*bb)
(D/'R7_NUMERIC.json').write_text(json.dumps(o,indent=2)+'\n');print(o)
