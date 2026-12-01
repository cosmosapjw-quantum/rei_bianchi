"""Use original AX08 T0 1001-point grids; source-qualified T1 archives 000/001; actual T2."""
import event_clock as ec
from pathlib import Path
import numpy as np, json,hashlib,tarfile,io,csv,gzip,subprocess as sp
D=Path(__file__).resolve().parent;repo=D.parents[1]
def gitblob(rev,path):return sp.check_output(['git','-C',str(repo),'show',rev+':'+path])
def tab(raw):
 return list(csv.DictReader(io.StringIO(gzip.decompress(raw).decode())))
def orig_interp(v,mode,q):
 u=np.log(v['a']);p=np.log(q) if mode=='fixed_a' else ec.interp(v['time_s'],u,q)
 assert p.min()>=u[0] and p.max()<=u[-1]
 return p
def at(v,mode,q,k):
 u=np.log(v['a']);return ec.interp(u,v[k],orig_interp(v,mode,q))
def t1_chain(case):
 rows=[];info=[]
 for seg in ['000','001','002']:
  arc=ec.T/f'T1_{case}_segment_{seg}.tar.gz';man=ec.load(Path(str(arc)+'.manifest.json'));key=f'cases/{case}/segment_{seg}/history.csv'
  with tarfile.open(arc) as t:raw=t.extractfile(key).read()
  assert len(raw)==man[key]['bytes'] and ec.hs(raw)==man[key]['sha256']
  x=ec.arrays(raw);info.append(dict(segment=seg,sha=ec.hs(raw),a=[float(x['a'][0]),float(x['a'][-1])],time_s=[float(x['time_s'][0]),float(x['time_s'][-1])],rows=len(x['a'])))
  if rows:assert all(x[k][0]==rows[-1][k][-1] for k in x)
  rows.append(x)
 y={k:np.concatenate([rows[0][k]]+[v[k][1:] for v in rows[1:]]) for k in rows[0]}
 assert np.all(np.diff(y['a'])>0) and np.all(np.diff(y['time_s'])>0)
 return y,info
def main():
 base=ec.load(D/'BASELINE.json')['base'];prefix='research/rei_ax11_t1_wave_20261116';ref=json.loads(gitblob(base,prefix+'/receipts/BASELINE_REUSE.json'))
 pin=ref['source_pin'];data={};refs={};run=ec.load(D/'RUN.json')['rows']
 for case in ['ZERO','PLUS']:
  row=next(r for r in run if r['case']==case);f=ec.S/case/'history.csv';assert ec.sha(f)==row['manifest']['history.csv']
  curr=ec.arrays(f.read_bytes());chain=[]
  for name in ['r118c4am_event_clock','r118c4an_native_event','r118c4ao_stage_event','r118c4ap_threshold_remap','r118c4aq_characteristic','r118c4ar_coupled_packets','r118c4as_rate_merge','r118c4at_future_merge','r118c4au_crossing_clock','r118c4av_recursive_crossing','r118c4aw_long_gauss','r118c4ax_time_refine','r118c4ay_midpoint','r118c4az_adaptive_fit','r118c4ba_mixed_controller','r118c4bb_residual_newton']:
   p=ec.Y.parent/name;rr=next(z for z in ec.load(p/'RUN.json')['rows'] if z['case']==case);raw=b''.join((p/v['name']).read_bytes() for v in rr['parts']);assert ec.hs(raw)==rr['archive_sha']
   with tarfile.open(fileobj=io.BytesIO(raw)) as tf:bb=tf.extractfile('history.csv').read()
   assert ec.hs(bb)==rr['manifest']['history.csv'];v=ec.arrays(bb)
   if chain:assert all(chain[-1][k][-1]==v[k][0] for k in v)
   chain.append(v)
  assert all(chain[-1][k][-1]==curr[k][0] for k in curr);chain.append(curr)
  data['T2',case]={k:np.concatenate([chain[0][k]]+[v[k][1:] for v in chain[1:]]) for k in curr};data['T1',case],refs[case]=t1_chain(case)
 fields=['x_HI','x_HII','x_HeI','x_HeII','x_HeIII','xe_per_H','temperature_K'];rows={};raw={};bind={}
 for mode in ['fixed_a','fixed_t']:
  item=ref['tables'][mode];bb=gitblob(pin,item['repo_relative_path']);assert ec.hs(bb)==item['sha256'] and len(bb)==item['bytes']
  b0=tab(bb);comp=gitblob(base,prefix+f'/results_v1/comparison_{mode}.csv.gz');b1=tab(comp)
  assert len(b0)==len(b1)==1001
  bind[mode]=dict(T0_path=item['repo_relative_path'],T0_sha=item['sha256'],T1_comparison_sha=ec.hs(comp),source_pin=pin)
  q0=np.array([float(x['coordinate']) for x in b0]);q1=np.array([float(x['coordinate']) for x in b1]);assert np.array_equal(q0,q1)
  coordinate=1/(1+q0) if mode=='fixed_a' else q0;key='a' if mode=='fixed_a' else 'time_s';lo=max(v[key][0] for v in data.values());hi=min(v[key][-1] for v in data.values())
  ix=np.flatnonzero((coordinate>=lo)&(coordinate<=hi));q=coordinate[ix];assert len(q)>1
  raw[mode+'_indices']=ix;raw[mode+'_coordinate']=q
  obs={}
  for k in fields:
   v0={c:np.array([float(b0[i][k+'_'+c.lower()]) for i in ix]) for c in ['ZERO','PLUS']}
   v1={c:np.array([float(b1[i][k+'_T1_'+c]) for i in ix]) for c in ['ZERO','PLUS']}
   for c in ['ZERO','PLUS']:
    chk=np.array([float(b1[i][k+'_T0_'+c]) for i in ix]);assert np.array_equal(v0[c],chk),(mode,k,c)
   v1raw={c:at(data['T1',c],mode,q,k) for c in ['ZERO','PLUS']}
   parity=max(float(np.max(abs(v1raw[c]-v1[c]))) for c in ['ZERO','PLUS'])
   assert parity<1e-10*max(1.,float(np.max(abs(v1['ZERO'])))),(mode,k,parity)
   v2={c:at(data['T2',c],mode,q,k) for c in ['ZERO','PLUS']}
   r0,r1,r2=[v['PLUS']-v['ZERO'] for v in [v0,v1,v2]]
   d01=r1-r0;d12=r2-r1
   floor=.01 if k=='temperature_K' else 1.243904055128545e-7 if k=='xe_per_H' else 1e-7;above=abs(r2)>=floor;ratio=np.abs(d12[above])/abs(r2[above])
   check=(v2['PLUS']-v1['PLUS'])-(v2['ZERO']-v1['ZERO']);assert np.max(abs(check-d12))<1e-12*max(1.,float(np.max(abs(v2['ZERO']))))
   obs[k]=dict(floor=floor,response_T0=ec.stats(r0),response_T1=ec.stats(r1),response_T2=ec.stats(r2),D01_pair=ec.stats(d01),D12_pair=ec.stats(d12),D12_ZERO=ec.stats(v2['ZERO']-v1['ZERO']),D12_PLUS=ec.stats(v2['PLUS']-v1['PLUS']),above_floor=int(above.sum()),above_floor_D12_below_tenth=int(np.count_nonzero(ratio<.1)),max_ratio_above_floor=float(np.max(ratio)) if len(ratio) else None,T1_raw_replay_maxabs=parity)
   for level,v in enumerate([v0,v1,v2]):
    for c in ['ZERO','PLUS']:raw[f'{mode}_{k}_T{level}_{c}']=v[c]
   raw[f'{mode}_{k}_D01_pair']=d01;raw[f'{mode}_{k}_D12_pair']=d12
  rows[mode]=dict(samples=len(ix),range=[float(q[0]),float(q[-1])],observables=obs)
 # T1 and T2 same exposure over entire new common segment with 000+001 archive chain.
 A,B=data['T2','ZERO'],data['T2','PLUS'];C,F=data['T1','ZERO'],data['T1','PLUS'];a0=max(A['a'][0],B['a'][0]);U,V,W,Z=[ec.exposure(v,a0) for v in [A,B,C,F]]
 lo=max(v['tau'][0] for v in [U,V,W,Z]);hi=min(v['tau'][-1] for v in [U,V,W,Z]);q=np.linspace(lo,hi,2049);raw['common_tau']=q
 out={}
 for key in ['a','time_s','zbar','x_HII','temperature_K']:
  r2=ec.interp(V['tau'],V[key],q)-ec.interp(U['tau'],U[key],q);r1=ec.interp(Z['tau'],Z[key],q)-ec.interp(W['tau'],W[key],q)
  out[key]=dict(T1=ec.stats(r1),T2=ec.stats(r2),difference=ec.stats(r2-r1));raw['tau_'+key+'_T1']=r1;raw['tau_'+key+'_T2']=r2
 np.savez_compressed(D/'THREE_LEVEL.npz',**raw)
 result=dict(scope='T0 original 1001-query tables, no T0 history reconstruction; actual T1 native 000/001/002 exact join and original sample replay; actual seventeen contiguous T2 segments. Original sample coordinates and floor. Adaptive tolerance targets are not step sizes; no convergence order or endpoint admission.',bindings=bind,T1_archives=refs,rows=rows,same_exposure_T1_T2=dict(range=[float(lo),float(hi)],observables=out),raw_sha=ec.sha(D/'THREE_LEVEL.npz'))
 ec.put(D/'THREE_LEVEL.json',result);print({k:{'samples':v['samples'],'x_HII':v['observables']['x_HII']} for k,v in rows.items()},flush=True)
if __name__=='__main__':main()
