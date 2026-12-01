from pathlib import Path
import json,hashlib,subprocess as sp,shutil,os,gzip
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4au_crossing_clock';P=Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1');TMP=Path.home()/'r118c4av_rei_diagnostic'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 assert not TMP.exists();TMP.mkdir();src=TMP/'source';shutil.copytree(P/'source',src)
 m=json.loads((P/'SOURCE_BINDING.json').read_text())['files'];checked={}
 for f,v in m.items():
  if (src/f).is_file():assert sha(src/f)==v['sha256'],f;checked[f]=v['sha256']
 assert len(checked)==126
 r=src/'rust/rei_microphysics';f=r/'src/axbi_driver.rs';orig=f.read_bytes();(r/'src/axbi_driver_original.txt').write_bytes(orig)
 assert orig.count(b'include_str!("axbi_driver.rs")')==1
 f.write_bytes(orig.replace(b'include_str!("axbi_driver.rs")',b'include_str!("axbi_driver_original.txt")')+(D/'recursive.inc').read_bytes())
 shutil.copy2(D/'recursive.rs',r/'examples/c4av_recursive.rs')
 env=os.environ|{'CARGO_TARGET_DIR':str(TMP/'target'),'CARGO_NET_OFFLINE':'true','CARGO_BUILD_JOBS':'2','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','AX11_CACHE':'1','AX11_LAZY':'1'}
 with (D/'RECURSIVE_BUILD.log').open('w') as log:rc=sp.run(['cargo','build','--release','--offline','--example','c4av_recursive'],cwd=r,env=env,stdout=log,stderr=sp.STDOUT,timeout=180).returncode
 assert rc==0
 b=TMP/'target/release/examples/c4av_recursive';(D/'RECURSIVE_BINARY.gz').write_bytes(gzip.compress(b.read_bytes(),mtime=0))
 rows=[]
 for case in ['ZERO','PLUS']:
  cmd=[str(b),str(Y/(case+'_start_config.cfg')),str(Y/(case+'_checkpoint.end.txt')),str(Y/(case+'_start_source_identity.txt')),case,str(D)]
  with (D/(case+'_PROBE.log')).open('w') as log:rc=sp.run(cmd,env=env,stdout=log,stderr=sp.STDOUT,timeout=180).returncode
  rows.append(dict(case=case,command=cmd,exit=rc));assert rc==0
 (D/'RECURSIVE.json').write_text(json.dumps(dict(source_files_checked=len(checked),source_binding_sha=sha(P/'SOURCE_BINDING.json'),original_driver_sha=hashlib.sha256(orig).hexdigest(),patched_driver_sha=sha(f),binary_sha=sha(b),rows=rows,files={p.name:sha(p) for p in D.glob('*.csv')}),indent=2))
if __name__=='__main__':main()
