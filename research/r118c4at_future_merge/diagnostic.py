from pathlib import Path
import json,hashlib,subprocess as sp,shutil,os,concurrent.futures
D=Path(__file__).resolve().parent;P=Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1');TMP=Path.home()/'r118c4at_rei_diagnostic'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 src=TMP/'source';existing=TMP.exists()
 if not existing:TMP.mkdir();shutil.copytree(P/'source',src)
 m=json.loads((P/'SOURCE_BINDING.json').read_text())['files'];checked={}
 for f,v in m.items():
  if (src/f).is_file():
   check=src/f
   if existing and f=='rust/rei_microphysics/src/axbi_driver.rs':check=check.with_name('axbi_driver_original.txt')
   assert sha(check)==v['sha256'],f;checked[f]=v['sha256']
 assert len(checked)==126
 r=src/'rust/rei_microphysics';f=r/'src/axbi_driver.rs';orig=(r/'src/axbi_driver_original.txt').read_bytes() if existing else f.read_bytes();(r/'src/axbi_driver_original.txt').write_bytes(orig)
 assert orig.count(b'include_str!("axbi_driver.rs")')==1
 patch=orig.replace(b'include_str!("axbi_driver.rs")',b'include_str!("axbi_driver_original.txt")')+(D/'future.inc').read_bytes()
 f.write_bytes(patch);ex=r/'examples/c4at_future.rs';shutil.copy2(D/'future.rs',ex)
 env=os.environ|{'CARGO_TARGET_DIR':str(TMP/'target'),'CARGO_NET_OFFLINE':'true','CARGO_BUILD_JOBS':'2','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','AX11_CACHE':'1','AX11_LAZY':'1'}
 with (D/'BUILD.log').open('w') as log:rc=sp.run(['cargo','build','--release','--offline','--example','c4at_future'],cwd=r,env=env,stdout=log,stderr=sp.STDOUT,timeout=180).returncode
 assert rc==0
 b=TMP/'target/release/examples/c4at_future';Y=D.parent/'r118c4as_rate_merge'
 def run(case):
  args=[str(b),str(Y/(case+'_start_config.cfg')),str(Y/(case+'_checkpoint.end.txt')),str(Y/(case+'_start_source_identity.txt')),case,str(D)]
  with (D/(case+'_PROBE.log')).open('w') as log:rc=sp.run(args,env=env,stdout=log,stderr=sp.STDOUT,timeout=600).returncode
  return dict(case=case,exit=rc,command=args,files={p.name:sha(p) for p in D.glob(case+'_*.csv')})
 with concurrent.futures.ThreadPoolExecutor(1) as pool:rows=list(pool.map(run,['ZERO','PLUS']))
 (D/'DIAGNOSTIC.json').write_text(json.dumps(dict(source_files_checked=len(checked),source_binding_sha=sha(P/'SOURCE_BINDING.json'),original_driver_sha=hashlib.sha256(orig).hexdigest(),patched_driver_sha=sha(f),binary_sha=sha(b),rows=rows),indent=2)+'\n')
 print(rows,flush=True);assert all(r['exit']==0 for r in rows)
if __name__=='__main__':main()
