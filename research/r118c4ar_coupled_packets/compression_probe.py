from pathlib import Path
import subprocess as sp,os,json,hashlib,shutil,concurrent.futures
D=Path(__file__).resolve().parent;T=Path.home()/'r118c4ar_rei_diagnostic';R=T/'source/rust/rei_microphysics';Y=D.parent/'r118c4aq_characteristic'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 j=json.loads((D/'DIAGNOSTIC.json').read_text());assert sha(R/'src/axbi_driver.rs')==j['patched_driver_sha'];assert sha(T/'target/release/examples/c4ar_coupled')==j['binary_sha']
 ex=R/'examples/c4ar_compression_probe.rs';assert not ex.exists();shutil.copy2(D/'compression_probe.rs',ex)
 env=os.environ|{'CARGO_TARGET_DIR':str(T/'target'),'CARGO_NET_OFFLINE':'true','CARGO_BUILD_JOBS':'2','AX11_CACHE':'1','AX11_LAZY':'1'}
 with (D/'COMPRESS_BUILD.log').open('w') as f:rc=sp.run(['cargo','build','--release','--offline','--example','c4ar_compression_probe'],cwd=R,env=env,stdout=f,stderr=sp.STDOUT,timeout=180).returncode
 assert rc==0
 b=T/'target/release/examples/c4ar_compression_probe'
 def go(case):
  args=[str(b),str(Y/(case+'_start_config.cfg')),str(Y/(case+'_checkpoint.end.txt')),str(Y/(case+'_start_source_identity.txt')),case,str(D)]
  with (D/(case+'_COMPRESS.log')).open('w') as f:rc=sp.run(args,env=env,stdout=f,stderr=sp.STDOUT,timeout=180).returncode
  return dict(case=case,exit=rc,command=args,files={p.name:sha(p) for p in D.glob(case+'_COMPRESS*.csv')})
 with concurrent.futures.ThreadPoolExecutor(2) as p:rows=list(p.map(go,['ZERO','PLUS']))
 assert all(r['exit']==0 for r in rows)
 (D/'COMPRESS_RECEIPT.json').write_text(json.dumps(dict(driver_sha=j['patched_driver_sha'],binary_sha=sha(b),example_sha=sha(ex),rows=rows),indent=2)+'\n');print(rows,flush=True)
if __name__=='__main__':main()
