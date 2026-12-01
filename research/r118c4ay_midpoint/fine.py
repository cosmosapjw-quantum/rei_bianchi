from pathlib import Path
import json,hashlib,subprocess as sp,shutil,os,gzip,time
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ax_time_refine';TMP=Path.home()/'r118c4ay_rei_diagnostic';r=TMP/'source/rust/rei_microphysics';L=D/'fine'
L.mkdir(exist_ok=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
x=json.loads((D/'CANDIDATE.json').read_text());f=r/'src/axbi_driver.rs';assert sha(f)==x['patched_driver_sha']
orig=(r/'src/axbi_driver_original.txt').read_bytes();assert hashlib.sha256(orig).hexdigest()==x['original_driver_sha']
assert (r/'examples/c4ay_candidate.rs').read_bytes()==(D/'candidate.rs').read_bytes()
shutil.copy2(D/'fine.rs',r/'examples/c4ay_fine.rs')
env=os.environ|{'CARGO_TARGET_DIR':str(TMP/'target'),'CARGO_NET_OFFLINE':'true','CARGO_BUILD_JOBS':'2','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','AX11_CACHE':'1','AX11_LAZY':'1'}
with (L/'BUILD.log').open('w') as log:rc=sp.run(['cargo','build','--release','--offline','--example','c4ay_fine'],cwd=r,env=env,stdout=log,stderr=sp.STDOUT,timeout=180).returncode
assert rc==0
b=TMP/'target/release/examples/c4ay_fine';(L/'BINARY.gz').write_bytes(gzip.compress(b.read_bytes(),mtime=0));rows=[]
for case in ['ZERO','PLUS']:
 cmd=[str(b),str(Y/(case+'_start_config.cfg')),str(Y/(case+'_checkpoint.end.txt')),str(Y/(case+'_start_source_identity.txt')),case,str(L)]
 start=time.monotonic()
 with (L/(case+'_RUN.log')).open('w') as log:
  try:rc=sp.run(cmd,env=env,stdout=log,stderr=sp.STDOUT,timeout=180).returncode
  except sp.TimeoutExpired:rc=124
 rows.append(dict(case=case,command=cmd,exit=rc,seconds=time.monotonic()-start));print(rows[-1],flush=True)
 # retain actual partial lane records even if time limited
(L/'RUN.json').write_text(json.dumps(dict(scope='extended temporal refinement of same actual guarded source8 diagnostic and rational midpoint positivity threshold; no native solver change',original_driver_sha=x['original_driver_sha'],patched_driver_sha=x['patched_driver_sha'],binary_sha=sha(b),rows=rows,files={p.name:sha(p) for p in L.iterdir() if p.is_file()}),indent=2))
assert all(v['exit']==0 for v in rows)
