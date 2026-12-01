"""Single bounded C8 extension; exact baseline remains in its own output files."""
from pathlib import Path
import json,hashlib,subprocess as sp,shutil,os,gzip
D=Path(__file__).resolve().parent;L=D/'long_span65536';TMP=Path.home()/'r118c4at_rei_diagnostic'
Y=D.parent/'r118c4as_rate_merge';R=TMP/'source/rust/rei_microphysics'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 orig=(R/'src/axbi_driver_original.txt').read_bytes()
 prior=json.loads((D/'DIAGNOSTIC.json').read_text());assert hashlib.sha256(orig).hexdigest()==prior['original_driver_sha']
 f=R/'src/axbi_driver.rs';f.write_bytes(orig.replace(b'include_str!("axbi_driver.rs")',b'include_str!("axbi_driver_original.txt")')+(D/'long.inc').read_bytes())
 shutil.copy2(D/'long.rs',R/'examples/c4at_long.rs')
 env=os.environ|{'CARGO_TARGET_DIR':str(TMP/'target'),'CARGO_NET_OFFLINE':'true','CARGO_BUILD_JOBS':'2','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','AX11_CACHE':'1','AX11_LAZY':'1'}
 with(L/'BUILD.log').open('w')as log:rc=sp.run(['cargo','build','--release','--offline','--example','c4at_long'],cwd=R,env=env,stdout=log,stderr=sp.STDOUT,timeout=180).returncode
 assert rc==0
 b=TMP/'target/release/examples/c4at_long';(L/'BINARY.gz').write_bytes(gzip.compress(b.read_bytes(),mtime=0));rows=[];probes={}
 def args(case,mode):return [str(b),str(Y/(case+'_start_config.cfg')),str(Y/(case+'_checkpoint.end.txt')),str(Y/(case+'_start_source_identity.txt')),case,str(L),mode]
 for case in ['ZERO','PLUS']:
  with(L/(case+'_PREFLIGHT.log')).open('w')as log:rc=sp.run(args(case,'probe'),env=env,stdout=log,stderr=sp.STDOUT,timeout=30).returncode
  assert rc==0
  probes[case]=json.loads((L/(case+'_OPPORTUNITIES.json')).read_text())
 for case in ['ZERO','PLUS']:
  p=probes[case];cmd=args(case,'run')
  if p['initial_stock_threshold_crossings']+p['initial_injection_threshold_crossings']==0:
   rows.append(dict(case=case,status='NOT_RUN_NO_PREDICTED_CROSSING'));continue
  try:
   with(L/(case+'_RUN.log')).open('w')as log:rc=sp.run(cmd,env=env,stdout=log,stderr=sp.STDOUT,timeout=300).returncode
  except sp.TimeoutExpired:rc=-1000
  rows.append(dict(case=case,status='COMPLETED'if rc==0 else'FAILED_PRESERVED',exit=rc,command=cmd))
  if rc!=0:break
 out=dict(scope='separate65536-span diagnostic, split256, same source16; never original native continuation',original_source_sha=prior['original_driver_sha'],patched_driver_sha=sha(f),binary_sha=sha(b),opportunities=probes,rows=rows,files={str(p.relative_to(L)):sha(p)for p in L.rglob('*')if p.is_file()and p.name!='LONG_RUN.json'})
 (L/'LONG_RUN.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
 assert all(r.get('exit',0)==0 for r in rows),'extension failed; preserved, do not widen tolerance'
if __name__=='__main__':main()
