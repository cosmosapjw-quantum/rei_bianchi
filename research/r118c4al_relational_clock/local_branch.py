"""Resolve full T1 nonmonotonicity with the physically matched local a window."""
import relational as r
import numpy as np,json
from pathlib import Path
D=Path(__file__).resolve().parent
def main():
 A=r.arrays((r.S/'ZERO/history.csv').read_bytes());B=r.arrays((r.S/'PLUS/history.csv').read_bytes())
 run=r.load(D/'RUN.json')
 for case in ['ZERO','PLUS']:
  assert r.sha(r.S/case/'history.csv')==next(z for z in run['rows'] if z['case']==case)['manifest']['history.csv']
 lo=min(A['a'][0],B['a'][0]);hi=max(A['a'][-1],B['a'][-1]);data=[];meta={}
 for case in ['ZERO','PLUS']:
  v,digest=r.t1(case);a=v['a'];x=v['x_HII'];j=max(0,np.searchsorted(a,lo,'left')-1);k=min(len(a),np.searchsorted(a,hi,'right')+1)
  assert a[j]<=lo and a[k-1]>=hi
  vv={key:z[j:k] for key,z in v.items()};assert np.all(np.diff(vv['x_HII'])>0)
  meta[case]=dict(source_sha=digest,full_nonpositive_x_steps=int((np.diff(x)<=0).sum()),local_indices=[int(j),int(k)],local_a=[float(a[j]),float(a[k-1])],local_min_dx=float(np.min(np.diff(vv['x_HII']))))
  data.append(vv)
 C,F=data;lx=max(v['x_HII'][0] for v in [A,B,C,F]);hx=min(v['x_HII'][-1] for v in [A,B,C,F]);assert lx<hx
 x=np.linspace(lx,hx,1025);p=r.inverse_pair(A,B,x);q=r.inverse_pair(C,F,x)
 np.savez_compressed(D/'LOCAL_BRANCH.npz',x=x,**{'T2_'+k:v for k,v in p.items()},**{'T1_'+k:v for k,v in q.items()})
 out=dict(scope='T1 monotone local a-window bracketing T2 segment, common x support only; no global inversion or convergence order',a_window=[float(lo),float(hi)],range=[float(lx),float(hx)],branches=meta,T2={k:r.stats(v) for k,v in p.items()},T1={k:r.stats(v) for k,v in q.items()},difference={k:r.stats(p[k]-q[k]) for k in p},raw_sha=r.sha(D/'LOCAL_BRANCH.npz'),parent_sha=r.sha(D/'RELATIONAL.json'))
 (D/'LOCAL_BRANCH.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2),flush=True)
if __name__=='__main__':main()
