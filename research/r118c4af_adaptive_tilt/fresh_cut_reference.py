"""Recompute continuous oracle at the new captured actual state, not C4AC input."""
from pathlib import Path
import json,hashlib,sys,importlib.util
import numpy as np
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ac_native_hybrid'
sp=importlib.util.spec_from_file_location('old_threshold',Y/'threshold_common.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
m.ab.S=D/'event_only_NATIVE.log'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 cases,nodes=m.ab.read();j=json.loads((D/'CUT_AUDIT.json').read_text());z=np.load(D/'CUT_AUDIT.npz');rows=[];arr={}
 for q in j['rows']:
  if 'prior_inputs_exact' not in q:continue
  key=tuple(q['key']);base=(key[0],0,0.);v=m.run(cases[base],cases[key],16);u=m.run(cases[base],cases[key],32)
  ref=np.array(list(map(float,u['ref'])));g=u['gross'];tag=str(key)
  err=lambda x:float(max(np.divide(abs(x-ref),g,out=np.zeros_like(g),where=g>0)))
  q=dict(key=list(key),counts=q['counts'],old_native_error=err(z[tag+'_native']),common_native_error=err(z[tag+'_common']),quadrature_refinement=err(np.array(list(map(float,v['ref'])))),continuous_stable_error=err(u['stable']))
  assert q['quadrature_refinement']<1e-10 and q['continuous_stable_error']<1e-12
  rows.append(q);arr[tag+'_ref']=ref;arr[tag+'_gross']=g;print(q,flush=True)
 (D/'FRESH_CUT.json').write_text(json.dumps(dict(rows=rows,capture_sha=sha(D/'event_only_NATIVE.log'),prior_script_sha=sha(Y/'threshold_common.py'),scope='fresh MP65 continuous bounded-exponential reference at new captured state; native discrete tilt comparison, not exact same measure'),indent=2)+'\n');np.savez_compressed(D/'FRESH_CUT.npz',**arr)
if __name__=='__main__':main()
