import hashlib,json,time,os,subprocess,concurrent.futures,sys
from pathlib import Path
Q=Path(__file__).resolve().parent;X=Path.home()/'rei_full_history_20261201_build/target/release/examples/rei_full_history';P=Q.parent/'r118c4ba_mixed_controller'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(X)==json.loads((Q/'BUILD.json').read_text())['exe_sha']
phase=sys.argv[1]
if phase=='initial':
 jobs=[('packet',n,s,20006,0.) for n,s in [(1024,16),(4096,16),(4096,32)]]+[('nodal',n,s,0,2.5e-5) for n,s in [(32,16),(64,16),(32,32),(64,32)]]
elif phase=='refine':
 jobs=[('packet',8192,32,20006,0.),('packet',4096,32,20007,0.),('packet',4096,0,20006,0.)]
else:raise ValueError(phase)
def run(k):
 case,(kind,n,s,b,tol)=k;tag=f'{case}_{kind}_{n}_S{s}_B{b}';d=Q/'runs'/tag;d.mkdir(parents=True,exist_ok=False)
 cfg=P/f'{case}_start_config.cfg';ident=P/f'{case}_start_source_identity.txt';csv=d/'RESULT.csv'
 cmd=[str(X),str(cfg),str(ident),str(csv),kind,str(n),str(s),str(b),str(tol)]
 t=time.monotonic()
 with (d/'RUN.log').open('w') as f:
  try:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,env=os.environ|{'AX11_CACHE':'1','AX11_LAZY':'1','OPENBLAS_NUM_THREADS':'1','RAYON_NUM_THREADS':'1'},timeout=195);rc=r.returncode
  except subprocess.TimeoutExpired:rc=124
 j=dict(tag=tag,case=case,kind=kind,n=n,source_sub=s,bins=b,target=tol,exit=rc,seconds=time.monotonic()-t,argv=cmd,cfg_sha=sha(cfg),identity_sha=sha(ident),raw_sha=sha(csv) if csv.exists() else None,log_sha=sha(d/'RUN.log'))
 (d/'RECEIPT.json').write_text(json.dumps(j,indent=2)+'\n');print(tag,rc,j['seconds'],flush=True);return j
work=[(c,j) for j in jobs for c in ['ZERO','PLUS']]
with concurrent.futures.ThreadPoolExecutor(6) as pool:r=list(pool.map(run,work))
(Q/f'EXECUTION_{phase}.json').write_text(json.dumps(r,indent=2)+'\n')
