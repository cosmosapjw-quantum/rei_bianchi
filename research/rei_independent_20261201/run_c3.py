from pathlib import Path
import subprocess as sp,os,json,time,hashlib,concurrent.futures as cf
Q=Path(__file__).resolve().parent
D=Path.home()/'rei_independent_20261201_native';EXE=D/'target/release/examples/rei_independent';ROOT=Q.parent/'r118c4ba_mixed_controller'
# Actual common checkpoint .1506, end .1517. Only a subset of the tensor product,
# with one-coordinate changes at tight native target. Third time level base grid.
jobs=[('single_ZERO',['single','ZERO']),('single_PLUS',['single','PLUS'])]
for name,ne,nmu,ns,t,pc in [
 ('base_T0',16,8,16,6.25e-7,0),('base_T1',16,8,16,1.5625e-7,0),('base_T2',16,8,16,3.90625e-8,0),
 ('E32_T1',32,8,16,1.5625e-7,0),('E64_T1',64,8,16,1.5625e-7,0),
 ('S32_T1',16,8,32,1.5625e-7,0),('E32S32_T1',32,8,32,1.5625e-7,0),
 ('A16_T1',16,16,16,1.5625e-7,0),('A32_T1',16,32,16,1.5625e-7,0),
 ('E32S32A16_T1',32,16,32,1.5625e-7,0),('paired_T0',16,8,16,6.25e-7,1)
]:jobs.append((name,['pair',name,str(ne),str(nmu),str(ns),str(t),str(pc)]))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(job):
 name,args=job;start=time.monotonic();cmd=[str(EXE),str(ROOT),str(Q)]+args
 with (Q/f'C3_{name}.log').open('w') as f:
  try:r=sp.run(cmd,env=os.environ|{'AX11_CACHE':'1','AX11_LAZY':'1','OPENBLAS_NUM_THREADS':'1'},stdout=f,stderr=sp.STDOUT,timeout=210).returncode
  except sp.TimeoutExpired:r=124
 out=dict(name=name,command=cmd,exit=r,seconds=time.monotonic()-start)
 print(json.dumps(out),flush=True)
 return out
with cf.ThreadPoolExecutor(4) as p:result=list(p.map(run,jobs))
(Q/'C3_EXECUTION.json').write_text(json.dumps(dict(anchors={c:sha(Q/f'{c}_anchor.txt') for c in ['ZERO','PLUS']},exe_sha=sha(EXE),lanes=result),indent=2))
print('C3 ended',sum(r['exit']==0 for r in result),'of',len(result),flush=True)
