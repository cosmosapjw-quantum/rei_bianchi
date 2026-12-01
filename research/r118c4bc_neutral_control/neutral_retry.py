from pathlib import Path
import json,hashlib,subprocess as sp,shutil,os,gzip
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4ba_mixed_controller';P=Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1');TMP=Path.home()/'r118c4bc_rei_neutral'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 assert TMP.exists();src=TMP/'source'
 m=json.loads((P/'SOURCE_BINDING.json').read_text())['files'];checked={}
 for f,v in m.items():
  if (src/f).is_file():
   q=src/f
   if f=='rust/rei_microphysics/src/axbi_driver.rs':q=q.with_name('axbi_driver_original.txt')
   assert sha(q)==v['sha256'],f;checked[f]=v['sha256']
 assert len(checked)==126
 r=src/'rust/rei_microphysics';f=r/'src/axbi_driver.rs';orig=(r/'src/axbi_driver_original.txt').read_bytes();assert f.read_bytes()==orig.replace(b'include_str!("axbi_driver.rs")',b'include_str!("axbi_driver_original.txt")')+(D/'first/neutral.inc').read_bytes()
 assert orig.count(b'include_str!("axbi_driver.rs")')==1
 f.write_bytes(orig.replace(b'include_str!("axbi_driver.rs")',b'include_str!("axbi_driver_original.txt")')+(D/'neutral.inc').read_bytes())
 shutil.copy2(D/'neutral.rs',r/'examples/c4bc_neutral.rs')
 env=os.environ|{'CARGO_TARGET_DIR':str(TMP/'target'),'CARGO_NET_OFFLINE':'true','CARGO_BUILD_JOBS':'2','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','AX11_CACHE':'1','AX11_LAZY':'1'}
 with (D/'NEUTRAL_BUILD.log').open('w') as log:rc=sp.run(['cargo','build','--release','--offline','--example','c4bc_neutral'],cwd=r,env=env,stdout=log,stderr=sp.STDOUT,timeout=180).returncode
 assert rc==0
 b=TMP/'target/release/examples/c4bc_neutral';(D/'NEUTRAL_BINARY.gz').write_bytes(gzip.compress(b.read_bytes(),mtime=0))
 rows=[]
 for case in ['ZERO','PLUS']:
  cmd=[str(b),str(Y/(case+'_start_config.cfg')),str(Y/(case+'_checkpoint.end.txt')),str(Y/(case+'_start_source_identity.txt')),case,str(D)]
  with (D/(case+'_PROBE.log')).open('w') as log:rc=sp.run(cmd,env=env,stdout=log,stderr=sp.STDOUT,timeout=620).returncode
  rows.append(dict(case=case,command=cmd,exit=rc));assert rc==0
 (D/'NEUTRAL_RUN.json').write_text(json.dumps(dict(source_files_checked=len(checked),source_binding_sha=sha(P/'SOURCE_BINDING.json'),original_driver_sha=hashlib.sha256(orig).hexdigest(),patched_driver_sha=sha(f),binary_sha=sha(b),rows=rows,files={p.name:sha(p) for p in D.glob('*.csv')}),indent=2))
if __name__=='__main__':main()
