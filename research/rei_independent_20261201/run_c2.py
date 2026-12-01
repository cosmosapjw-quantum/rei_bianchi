from pathlib import Path
import subprocess as sp,os,json,time,hashlib,concurrent.futures as cf
Q=Path(__file__).resolve().parent
D=Path.home()/'rei_independent_20261201_native'
EXE=D/'target/release/examples/rei_independent'
ROOT=Q.parent/'r118c4ba_mixed_controller'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(case):
 start=time.monotonic();cmd=[str(EXE),str(ROOT),str(Q),'prepare',case]
 with (Q/f'C2_{case}.log').open('w') as f:
  r=sp.run(cmd,env=os.environ|{'AX11_CACHE':'1','AX11_LAZY':'1','OPENBLAS_NUM_THREADS':'1'},stdout=f,stderr=sp.STDOUT,timeout=220)
 return dict(case=case,command=cmd,exit=r.returncode,seconds=time.monotonic()-start)
with cf.ThreadPoolExecutor(2) as p:r=list(p.map(run,['ZERO','PLUS']))
result=dict(runs=r,inputs={f:sha(ROOT/f) for c in ['ZERO','PLUS'] for f in [c+'_checkpoint.end.txt',c+'_start_config.cfg',c+'_start_source_identity.txt']},exe_sha=sha(EXE))
(Q/'C2_EXECUTION.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2),flush=True)
assert all(v['exit']==0 for v in r)
