import json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
B=D.parent/'rei_receiver_cells_20261202'
def read(f):
    a=np.genfromtxt(f,delimiter=',',names=True)
    assert all(np.isfinite(a[k]).all() for k in a.dtype.names)
    return a
def maxabs(a):return float(np.max(np.abs(a)))
all_runs={p.stem:read(p) for p in (D/'screens').glob('*.csv')}
base=all_runs['f1']
assert all(np.array_equal(v['a'],base['a']) for v in all_runs.values())
assert all(v['minEigen'].min()>0 and v['maxCollisionEnergyRel'].max()<=1e-12 for v in all_runs.values())
zero={run:{k:maxabs(all_runs[run][k]) for k in ('I2','I4','Qspin2','tangentI2','tangentQspin2')} for run in ('f0','native_zero')}
assert max(max(v.values()) for v in zero.values())<1e-10
results={}
for k,tk in [('I2','tangentI2'),('Qspin2','tangentQspin2')]:
    levels=[]
    for name,h in [('1',1.),('0.5',.5),('0.25',.25),('0.125',.125)]:
        p=all_runs['f'+name];m=all_runs['f-'+name]
        diff=(p[k]-m[k])/(2*h)-base[tk]
        levels.append(dict(factor=h,full_end=float(p[k][-1]),tangent_end=float(p[tk][-1]),
            centered_max_abs=maxabs(diff),central_end_abs=float(abs(diff[-1])),
            finite_residual=maxabs(p[k]-p[tk]),negative_full_end=float(m[k][-1])))
    for i in range(1,len(levels)):
        levels[i]['centered_order']=float(np.log2(levels[i-1]['centered_max_abs']/levels[i]['centered_max_abs']))
    results[k]=levels
ref32,ref64=all_runs['ref32'],all_runs['ref64']
native=read(B/'POL_PLUS_N64_S1.csv')
ix=np.searchsorted(native['a'],base['a'][1:]);assert np.allclose(native['a'][ix],base['a'][1:],rtol=1e-13,atol=1e-15)
diffs={k:dict(time=maxabs(base[k]-ref32[k]),angles=maxabs(ref64[k]-ref32[k]),
    native_full=maxabs(native[k][ix]-ref64[k][1:])) for k in ('I0','I2','I4','Qspin2')}
payload=dict(zero=zero,levels=results,refinement=diffs,endpoint={k:float(base[k][-1]) for k in base.dtype.names},samples=len(base),
        note='Factors scale the prescribed native LRS b path at the same physical opacity/clock. This is not an independently solved gas family.')
assert all(all(1.75<row['centered_order']<2.25 for row in l[1:]) for l in results.values()), results
(D/'SCREEN.json').write_text(json.dumps(payload,indent=2)+'\n')
print(json.dumps({k:[(i['factor'],i['centered_max_abs']) for i in v] for k,v in results.items()}))
