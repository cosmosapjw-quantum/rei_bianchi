"""Compare native actual common-cut reprepare with original native and C4AC continuous reference."""
from pathlib import Path
import json,hashlib
import numpy as np
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ac_native_hybrid';K=D.parent/'r118c4k_moving_nodes'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def captures(p):
 a={}
 for l in p.open():
  if l.startswith('C4K_CASE,'):
   v=l.strip().split(',');a[(int(v[1]),int(v[2]),float(v[3]))]=np.array(v[4:],float)
 return a
def main():
 a=captures(D/'event_only_NATIVE.log');b=captures(K/'1024_4_base.log')
 same_keys=set(a)==set(b);assert same_keys and len(a)==45
 source_equal=all(np.array_equal(a[k],b[k]) for k in a)
 prior=json.loads((Y/'THRESHOLD.json').read_text());z=np.load(Y/'THRESHOLD.npz');rows=[];arr={}
 for line in (D/'event_only_NATIVE.log').open():
  if not line.startswith('C4AD_CUT,'):continue
  v=line.strip().split(',');key=(int(v[1]),int(v[2]),float(v[3]));cnt=list(map(int,v[4:8]));p,q,p0,q0=np.array(v[8:],float).reshape(4,13)
  assert np.array_equal(p0,a[key[0],0,0.][12:]) and np.array_equal(q0,a[key][12:])
  scale=np.maximum(abs(p0)+abs(q0),1e-300);gap=max(np.max(abs(p-p0)/scale),np.max(abs(q-q0)/scale))
  # endpoint-normalized absolute difference and finite signal relative only where nonzero.
  dc=q-p;dn=q0-p0;den=np.maximum(abs(p0)+abs(q0),1e-300);de=float(max(abs(dc-dn)/den))
  row=dict(key=list(key),counts=cnt,common_same_count=cnt[2]==cnt[3],old_same_count=cnt[0]==cnt[1],primal_endpoint_scaled=float(gap),delta_endpoint_scaled=de)
  tag=str(key);arr[tag+'_common']=dc;arr[tag+'_native']=dn;arr[tag+'_endpoint']=np.stack([p,q,p0,q0])
  # Same actual C4K represented source and old native outputs needed before using C4AC MP reference.
  hit=next((x for x in prior['rows'] if tuple(x['key'])==key),None)
  if hit is not None:
   g=z[tag+'_gross'];ref=z[tag+'_ref'];same=np.array_equal(a[key][:12],b[key][:12]) and np.array_equal(a[key[0],0,0.][:12],b[key[0],0,0.][:12])
   row['prior_inputs_exact']=bool(same)
   if same:
    err=lambda x:float(max(np.divide(abs(x-ref),g,out=np.zeros_like(g),where=g>0)))
    row.update(common_vs_continuous_gross=err(dc),native_vs_continuous_gross=err(dn))
  rows.append(row)
 assert len(rows)==40 and max(x['primal_endpoint_scaled'] for x in rows)<1e-10
 out=dict(rows=rows,source_sha=sha(D/'event_only_NATIVE.log'),old_capture_sha=sha(K/'1024_4_base.log'),prior_continuous_sha=sha(Y/'THRESHOLD.npz'),source_equal=bool(source_equal),scope='actual native reprepare with both endpoints threshold cuts, original discrete positive tilt retained; common counts do not imply identical q nodes')
 (D/'CUT_AUDIT.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');np.savez_compressed(D/'CUT_AUDIT.npz',**arr)
 print('captures',len(a),'exact old',source_equal,'rows',len(rows),'max primal',max(x['primal_endpoint_scaled'] for x in rows),'max delta endpoint',max(x['delta_endpoint_scaled'] for x in rows));print('old changed',sum(not r['old_same_count'] for r in rows),'common changed',sum(not r['common_same_count'] for r in rows))
 print([r for r in rows if 'prior_inputs_exact' in r])
if __name__=='__main__':main()
