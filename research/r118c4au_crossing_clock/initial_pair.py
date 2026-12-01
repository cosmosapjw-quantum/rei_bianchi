from pathlib import Path
import json,hashlib,subprocess as sp,shutil,os,gzip
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4at_future_merge';TMP=Path.home()/'r118c4au_rei_probe';r=TMP/'source/rust/rei_microphysics'
L=D/'initial_pair';L.mkdir(exist_ok=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
orig=(r/'src/axbi_driver_original.txt').read_bytes();assert hashlib.sha256(orig).hexdigest()==json.loads((D/'PROBE.json').read_text())['original_driver_sha']
f=r/'src/axbi_driver.rs';f.write_bytes(orig.replace(b'include_str!("axbi_driver.rs")',b'include_str!("axbi_driver_original.txt")')+(D/'initial_pair.inc').read_bytes())
shutil.copy2(D/'initial_pair.rs',r/'examples/c4au_initial_pair.rs')
env=os.environ|{'CARGO_TARGET_DIR':str(TMP/'target'),'CARGO_NET_OFFLINE':'true','CARGO_BUILD_JOBS':'2','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','AX11_CACHE':'1','AX11_LAZY':'1'}
with (L/'BUILD.log').open('w')as log:rc=sp.run(['cargo','build','--release','--offline','--example','c4au_initial_pair'],cwd=r,env=env,stdout=log,stderr=sp.STDOUT,timeout=180).returncode
assert rc==0
b=TMP/'target/release/examples/c4au_initial_pair';(L/'BINARY.gz').write_bytes(gzip.compress(b.read_bytes(),mtime=0));rows=[]
for case in ['ZERO','PLUS']:
 cmd=[str(b),str(Y/(case+'_start_config.cfg')),str(Y/(case+'_checkpoint.end.txt')),str(Y/(case+'_start_source_identity.txt')),case,str(L)]
 with (L/(case+'_RUN.log')).open('w')as log:rc=sp.run(cmd,env=env,stdout=log,stderr=sp.STDOUT,timeout=60).returncode
 rows.append(dict(case=case,command=cmd,exit=rc));assert rc==0
(L/'RUN.json').write_text(json.dumps(dict(scope='targeted initial checkpoint pair policy on one next-step-equivalent physical interval, not original production or recursive group algorithm',original_driver_sha=hashlib.sha256(orig).hexdigest(),patched_driver_sha=sha(f),binary_sha=sha(b),rows=rows,files={p.name:sha(p) for p in L.iterdir() if p.is_file()}),indent=2))
