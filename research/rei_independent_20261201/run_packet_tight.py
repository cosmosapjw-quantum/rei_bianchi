from pathlib import Path
import subprocess as sp,os,json,time,concurrent.futures as cf
Q=Path(__file__).resolve().parent;R=Q.parent/'r118c4ba_mixed_controller'
X=Path.home()/'rei_independent_20261201_packet_tight/target/release/examples/rei_independent_packet'
jobs=[]
for mode,split,sub,bins in [(3,128,0,20006),(3,512,0,20006),(3,2048,0,20006),(3,8192,0,20006),(3,512,16,20006),(3,2048,16,20006),(3,512,0,20007),(3,2048,0,20007)]:
 for c in ['ZERO','PLUS']:jobs.append((c,mode,split,sub,bins))
def run(j):
 c,m,s,sub,b=j;name=f'{c}_m{m}_n{s}_s{sub}_b{b}';d=Q/'packet_tight_runs'/name;d.mkdir(parents=True,exist_ok=False)
 cmd=[str(X),str(R/f'{c}_start_config.cfg'),str(Q/f'{c}_anchor.txt'),str(R/f'{c}_start_source_identity.txt'),c,str(d),str(m),str(s),str(sub),str(b)]
 t=time.monotonic()
 with (d/'RUN.log').open('w') as f:
  try:ret=sp.run(cmd,env=os.environ|{'AX11_CACHE':'1','AX11_LAZY':'1','OPENBLAS_NUM_THREADS':'1'},stdout=f,stderr=sp.STDOUT,timeout=215).returncode
  except sp.TimeoutExpired:ret=124
 r=dict(name=name,exit=ret,seconds=time.monotonic()-t,cmd=cmd);print(json.dumps(r),flush=True);return r
with cf.ThreadPoolExecutor(4) as pool:rs=list(pool.map(run,jobs))
(Q/'PACKET_TIGHT_EXECUTION.json').write_text(json.dumps(rs,indent=2))
