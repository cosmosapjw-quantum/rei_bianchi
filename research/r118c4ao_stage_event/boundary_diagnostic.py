from pathlib import Path
import os,sys,json,hashlib,shutil,subprocess as sp
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4an_native_event';T=Path.home()/'r118c4ao_rei_diagnostic'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 j=json.loads((D/'DIAGNOSTIC.json').read_text());r=T/'source/rust/rei_microphysics';f=r/'src/axbi_driver.rs';assert sha(f)==j['diagnostic_driver_sha'];prior=f.read_bytes()
 f.write_bytes(prior+(D/'boundary_probe.inc').read_bytes());example=r/'examples/c4ao_boundary_probe.rs';shutil.copy2(D/'boundary_probe.rs',example)
 env=os.environ|{'CARGO_TARGET_DIR':str(T/'target'),'CARGO_NET_OFFLINE':'true','CARGO_BUILD_JOBS':'2','AX11_CACHE':'1','AX11_LAZY':'1'}
 with (D/'BOUNDARY_BUILD.log').open('w') as l:rc=sp.run(['cargo','build','--release','--offline','--example','c4ao_boundary_probe'],cwd=r,env=env,stdout=l,stderr=sp.STDOUT,timeout=180).returncode
 assert rc==0
 b=T/'target/release/examples/c4ao_boundary_probe';rows=[]
 for case in ['ZERO','PLUS']:
  args=[str(b),str(Y/(case+'_start_config.cfg')),str(Y/(case+'_checkpoint.end.txt')),str(Y/(case+'_start_source_identity.txt')),case]
  p=D/(case+'_BOUNDARY.csv')
  with p.open('w') as out,(D/(case+'_BOUNDARY.log')).open('w') as l:rc=sp.run(args,env=env,stdout=out,stderr=l,timeout=60).returncode
  assert rc==0;rows.append(dict(case=case,exit=rc,sha=sha(p),command=args))
 (D/'BOUNDARY_DIAGNOSTIC.json').write_text(json.dumps(dict(original_diagnostic_sha=j['diagnostic_driver_sha'],extended_driver_sha=sha(f),binary_sha=sha(b),example_sha=sha(example),rows=rows,scope='isolated 32-step replay of exact original geometry_map; rate split before/after remap, threshold boundary vs in-grid interpolation'),indent=2)+'\n')
 print(rows,flush=True)
if __name__=='__main__':main()
