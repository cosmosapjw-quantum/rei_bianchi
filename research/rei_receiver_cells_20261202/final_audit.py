from pathlib import Path
import json,hashlib,ast,re
import numpy as np
from scipy.interpolate import PchipInterpolator as P
D=Path(__file__).resolve().parent;W=D.parents[1]
R=W/'research/rei_rust_integrated_20261202/reference'
OLD=W/'research/r118c4bd_two_lane_20261202'
gate=json.loads((R/'THREE_LEVEL.json').read_text());q=np.load(R/'THREE_LEVEL.npz')
fields={'x_HII':lambda a:a['xHII'],'x_HI':lambda a:1-a['xHII'],'x_HeI':lambda a:1-a['xHeII']-a['xHeIII'],'x_HeII':lambda a:a['xHeII'],'x_HeIII':lambda a:a['xHeIII'],'xe_per_H':lambda a:a['xe'],'temperature_K':lambda a:a['T']}
def load(p):return np.genfromtxt(p,names=True,delimiter=',',ndmin=1)
def pair(tag,pattern='{case}_{tag}.csv'):return {c:load(D/pattern.format(case=c,tag=tag)) for c in ['ZERO','PLUS']}
def delta(v,col,g,f):return P(v['PLUS'][col],f(v['PLUS']))(g)-P(v['ZERO'][col],f(v['ZERO']))(g)
def check(a,b,local=False):
 out={}
 for co,col in [('fixed_a','a'),('fixed_t','time_s')]:
  g=q[co+'_coordinate']
  if local:
   lo=max(v[c][col][0] for v in [a,b] for c in v);hi=min(v[c][col][-1] for v in [a,b] for c in v)
   g=g[(g>=lo)&(g<=hi)]
  rows={}
  for k,f in fields.items():
   u,v=delta(a,col,g,f),delta(b,col,g,f);act=abs(v)>=gate['rows'][co]['observables'][k]['floor'];er=abs(u-v)[act]/abs(v[act]);rows[k]=dict(active=int(sum(act)),miss=int(sum(er>=.1)),max_relative=float(max(er)) if len(er) else None,max_abs=float(max(abs(u-v))) if len(g) else None)
  out[co]=dict(coords=len(g),miss=sum(x['miss'] for x in rows.values()),active=sum(x['active'] for x in rows.values()),fields=rows)
 return out
cells=json.loads((D/'CELL_RESULTS.json').read_text())
for f in D.glob('*.csv'):
 if f.name=='queries.csv' or f.name.startswith('TIME_'):continue
 p=f.with_suffix('.exit')
 if p.exists():assert int(p.read_text())==0,(f,p.read_text())
 a=load(f)
 assert len(a)>0 and all(np.all(np.isfinite(a[k])) for k in a.dtype.names),f
 for k in ['Nres','Ures','photUres','ffRes','ff_res','gas_photon_res']:
  if k in a.dtype.names:assert max(abs(a[k]))<1e-7,(f,k,max(abs(a[k])))
 if 'xHII' in a.dtype.names:
  assert np.all((a['xHII']>=0)&(a['xHII']<=1)) and np.all(a['xHeII']>=0) and np.all(a['xHeIII']>=0) and np.all(a['xHeII']+a['xHeIII']<=1+1e-13)
 if 'root' in a.dtype.names:assert max(a['root'])<=1e-13
comparisons={}
for a,b in [('C128_T4096_A1_G3','C128_T8192_A1_G3'),('C256_T8192_A1_G3_P1','C512_T8192_A1_G3_P1'),('C512_T8192_A1_G3_P1','C1024_T8192_A1_G3_P1'),('C512_T8192_A1_G3_P1','C512_T16384_A1_G3_P1'),('C512_T8192_A1_G3_P1','C512_T8192_A2_G3_P1'),('C512_T4096_A1_G3_AL4','C512_T8192_A1_G3_AL4'),('C512_T4096_A1_G3_J6','C512_T8192_A1_G3_J6'),('C512_T8192_A1_G3_J6','C1024_T8192_A1_G3_J6'),('C512_T8192_A1_G3_J6','C512_T8192_A1_G3_J7')]:
 comparisons[a+' -> '+b]=check(pair(a),pair(b))
full=lambda n:pair(n,'FULL_{case}_T{tag}.csv')
comparisons['future 4096 -> 8192']=check(full(4096),full(8192))
late=lambda n:pair(n,'FUTURE_{case}_M{tag}.csv')
fine={c:load(OLD/f'window_fine_{c}/w128_s1_c0.csv') for c in ['ZERO','PLUS']}
for n in range(3):
 comparisons[f'late mode{n} -> matched uncompressed']=check(late(n),late(0),True)
 comparisons[f'late mode{n} -> fine uncompressed']=check(late(n),fine,True)
for tag,fmt in [('ground','GROUND_{case}_T{tag}.csv'),('combined','COMBINED_{case}_T{tag}.csv')]:
 if tag=='combined':comparisons['combined64 -> combined128']=check(pair(64,fmt),pair(128,fmt),True)
def end(v):return {c:{'T':float(a['T'][-1]),'xHII':float(a['xHII'][-1]),'peakPackets':int(max(a['packets'])) if 'packets' in a.dtype.names else None} for c,a in v.items()}|{'signed_T':float(v['PLUS']['T'][-1]-v['ZERO']['T'][-1])}
ends={f'late{n}':end(late(n)) for n in range(3)}|{f'full{n}':end(full(n)) for n in [4096,8192]}
for n,g in [(32,16),(64,16),(128,32)]:
 ends[f'ground{n}']=end(pair(f'{n}_G{g}','GROUND_{case}_T{tag}.csv'))
for n in [64,128]:ends[f'combined{n}']=end(pair(n,'COMBINED_{case}_T{tag}.csv'))
for n,x in [(256,60),(256,65536),(512,65536),(1024,131072)]:
 v=pair(f'{n}_X{x}','FF_{case}_N{tag}.csv');ends[f'ff{n}_{x}']=end(v)
 for c,a in v.items():ends[f'ff{n}_{x}'][c]|={'emission_fraction':float(a['ff_emit'][-1]/a['ff_gross'][-1]),'net':float(a['ff_net'][-1]),'res':float(max(abs(a['ff_res'])))}
aligned={}
for tag in ['C512_T8192_A1_G3_AL4','C512_T8192_A1_G3_J7']:
 aligned[tag]={}
 for c,a in pair(tag).items():
  aligned[tag][c]={}
  for co,col in [('fixed_a','a'),('fixed_t','time_s')]:
   g=q[co+'_coordinate'];v=a[col];idx=np.searchsorted(v,g).clip(1,len(v)-1);err=np.minimum(abs(v[idx]-g),abs(v[idx-1]-g))
   aligned[tag][c][co]=float(max(err))
atomic={}
for c in ['ZERO','PLUS']:
 a=load(D/f'ATOMIC_{c}_G64.csv');b=load(D/f'ATOMIC_{c}_G32.csv');assert np.all(a['compatible']==1)
 atomic[c]={str(k):{v:[float(min(x[v])),float(max(x[v]))] for v in ['number_ratio','heat_ratio']} for k in range(3) for x in [a[a['species']==k]]}
 atomic[c]['quadrature_max_rel']=max(float(max(abs(a[k]/b[k]-1))) for k in ['alpha_ground','kinetic_ground_ev'])
tracer={f.stem:{k:float(load(f)[k][-1]) for k in ['birthN','birthU','absHI','absHeI','absHeII','heatHI','heatHeI','heatHeII','Nres','Ures']} for f in sorted(D.glob('TRACER*.csv'))}
pol={f.stem:{k:float(load(f)[k][-1]) for k in ['tau','b','I0','I2','I4','Q0','Qspin2','freeI2','thinQspin2','maxCollisionEnergyRel','minEigen']} for f in sorted(D.glob('POL*.csv'))}
vis={f.stem:{k:float(load(f)[3][k]) for k in load(f).dtype.names} for f in sorted(D.glob('VIS*.csv'))}
tests={}
for n in ['INTEGRATED','MICRO']:
 assert int((D/f'FINAL_{n}_TEST.exit').read_text())==0
 s=(D/f'FINAL_{n}_TEST.log').read_text();assert 'test result: FAILED' not in s
 tests[n]=sum(int(x) for x in re.findall(r'test result: ok\. (\d+) passed;',s))
adj={c:ast.literal_eval((D/f'ADJOINT_{c}.txt').read_text()) for c in ['ZERO','PLUS']}
rct={c:ast.literal_eval((D/f'RCT_{c}.txt').read_text()) for c in ['ZERO','PLUS']}
for c,v in adj.items():assert v[3]<1e-11 and v[4]<1e-11
files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(D.glob('*.csv'))}
out=dict(cell_runs=len(cells['runs']),cell_steps=sum(v['steps'] for v in cells['runs'].values()),comparisons=comparisons,ends=ends,aligned=aligned,atomic=atomic,tracer=tracer,polarized=pol,visibility_z1p5=vis,adjoint=adj,rct=rct,tests=tests,sha256=files)
(D/'SUMMARY.json').write_text(json.dumps(out,indent=2)+'\n')
print('cell trajectories:',out['cell_runs'],'steps:',out['cell_steps'],'tests',tests)
for k,v in comparisons.items():print(k,[(c,x['miss'],x['active']) for c,x in v.items()])
print('exact coordinate distance:',aligned)
print('VERIFIED')
