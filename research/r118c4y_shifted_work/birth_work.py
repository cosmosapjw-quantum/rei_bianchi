"""Audit actual BASS/REI accepted DG birth and redshift work sidecar against mp."""
from pathlib import Path
import numpy as np,mpmath as mp,json,hashlib
D=Path(__file__).resolve().parent;B=Path.home()/'worktrees/bass-r109-native-20261124/research/r118c4y_incremental_source';src=B/'NATIVE.log'
mp.mp.dps=75
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 chunks=[];rs=[];sums=[];birth=[];allrows=[];refs=[]
 for l in src.read_text().splitlines():
  v=l.split(',')
  if v[0]=='C4Y_WORK':
   assert len(v)==30
   rs.append(v)
  elif v[0]=='C4Y_WORK_SUM':
   assert len(rs)==64
   call=int(v[1]);ph=[]
   for phase in [0,1]:
    rr=rs[32*phase:32*(phase+1)];assert all(int(x[1])==call and int(x[2])==phase and int(x[3])==i for i,x in enumerate(rr))
    vals=np.array([[float(x) for x in r[4:]] for r in rr]);a,b=map(mp.mpf,vals[0,:2]);F0=mp.matrix(vals[0,8:17].reshape(3,3,order='F').tolist());F1=mp.matrix(vals[0,17:26].reshape(3,3,order='F').tolist());iv0=F0.T**-1;iv1=F1.T**-1
    ee=[];ref=[]
    for r in vals:
     e=mp.mpf(r[2]);q=mp.matrix(r[5:8].tolist());s0=mp.norm(iv0*q)/a;s1=mp.norm(iv1*q)/b;ref.append(e*(s0-s1));ee.append(abs(mp.mpf(r[4])-ref[-1]))
    ph.append(mp.fsum(ref));allrows.append(vals);refs.append([float(x) for x in ref])
   raw,pre,post=map(lambda x:mp.mpf(float(x)),v[4:7]);ref=mp.fsum(ph);stab=pre+post
   sums.append(dict(call=call,a0=float(v[2]),a1=float(v[3]),raw=float(raw),stable=float(stab),reference=float(ref),raw_abs=float(abs(raw-ref)),stable_abs=float(abs(stab-ref)),raw_rel=float(abs(raw-ref)/max(abs(ref),mp.mpf('1e-300'))),stable_rel=float(abs(stab-ref)/max(abs(ref),mp.mpf('1e-300')))))
   chunks.append((call,ref,raw,stab));rs=[]
  elif v[0]=='C4W_DG':
   call=int(v[1]);u0,um,um1,u1,du=map(float,v[5:10]);birth.append(dict(call=call,a0=float(v[2]),a1=float(v[4]),birth=du,birth_residual=(um1-um)-du))
 assert not rs and len(sums)==len(birth)==33
 for r,b in zip(sums,birth):assert (r['call'],r['a0'],r['a1'])==(b['call'],b['a0'],b['a1']);r.update(birth=b['birth'],birth_residual=b['birth_residual'])
 accepted=[];final={}
 for call in range(1,12):
  ix=[i for i,x in enumerate(chunks) if x[0]==call];assert len(ix)==3
  assert sums[ix[0]]['a1']==sums[ix[1]]['a0']
  # first two half steps accepted by the native fine-coupled map; third is coarse estimator.
  group=ix[:2];ref=mp.fsum(chunks[i][1] for i in group);raw=mp.fsum(chunks[i][2] for i in group);stab=mp.fsum(chunks[i][3] for i in group)
  row=dict(call=call,reference=float(ref),raw=float(raw),stable=float(stab),raw_abs=float(abs(raw-ref)),stable_abs=float(abs(stab-ref)),birth_residual_max=max(abs(sums[i]['birth_residual']) for i in group));accepted.append(row);final[call]=(ref,raw,stab)
 # Actual H+/- .001 full fine intervals (call 10,11).
 p,m=final[10],final[11];a=[x-y for x,y in zip(p,m)];paired=dict(reference=float(a[0]),raw=float(a[1]),stable=float(a[2]),raw_relative=float(abs(a[1]-a[0])/abs(a[0])),stable_relative=float(abs(a[2]-a[0])/abs(a[0])))
 out=dict(native_log_sha=sha(src),work_source_sha=sha(B/'work.inc'),rows=sums,fine_calls=accepted,actual_H_pair=paired,max_nonzero_stable_relative=max(x['stable_rel'] for x in sums if x['reference']),max_nonzero_raw_relative=max(x['raw_rel'] for x in sums if x['reference']),scope='actual pre/post DG stock birth+collision; represented ray energy and coframe mp comparison, not arbitrary precision full source state; fine substeps and coarse estimator separated')
 np.savez_compressed(D/'BIRTH_WORK.npz',ray_rows=np.array(allrows),ray_reference=np.array(refs));(D/'BIRTH_WORK.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in out.items() if k not in ['rows','fine_calls']},indent=2))
if __name__=='__main__':main()
