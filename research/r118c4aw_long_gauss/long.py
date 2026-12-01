from pathlib import Path
import json,hashlib,subprocess as sp,shutil,os,gzip
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4av_recursive_crossing';P=Path('/mnt/extdrive/workdir/rei_ax11_t2_wave_20261118_v1');TMP=Path.home()/'r118c4aw_rei_diagnostic'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 src=TMP/'source'
 m=json.loads((P/'SOURCE_BINDING.json').read_text())['files'];checked={}
 r=src/'rust/rei_microphysics';f=r/'src/axbi_driver.rs';orig=(r/'src/axbi_driver_original.txt').read_bytes()
 for name,v in m.items():
  p=src/name
  if p.is_file():
   assert (hashlib.sha256(orig).hexdigest() if p==f else sha(p))==v['sha256'],name
   checked[name]=v['sha256']
 assert len(checked)==126
 assert f.read_bytes()==orig.replace(b'include_str!("axbi_driver.rs")',b'include_str!("axbi_driver_original.txt")')+(D/'long.inc').read_bytes()
 assert (r/'examples/c4aw_long.rs').read_bytes()==(D/'long.rs').read_bytes()
 b=TMP/'target/release/examples/c4aw_long';assert sha(b)==hashlib.sha256(gzip.decompress((D/'LONG_BINARY.gz').read_bytes())).hexdigest()
 env=os.environ|{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','AX11_CACHE':'1','AX11_LAZY':'1'}
 rows=[]
 for case in ['ZERO','PLUS']:
  cmd=[str(b),str(Y/(case+'_start_config.cfg')),str(Y/(case+'_checkpoint.end.txt')),str(Y/(case+'_start_source_identity.txt')),case,str(D)]
  with (D/(case+'_PROBE.log')).open('w') as log:rc=sp.run(cmd,env=env,stdout=log,stderr=sp.STDOUT,timeout=180).returncode
  rows.append(dict(case=case,command=cmd,exit=rc));assert rc==0
 (D/'LONG.json').write_text(json.dumps(dict(source_files_checked=len(checked),source_binding_sha=sha(P/'SOURCE_BINDING.json'),original_driver_sha=hashlib.sha256(orig).hexdigest(),patched_driver_sha=sha(f),binary_sha=sha(b),rows=rows,files={p.name:sha(p) for p in D.glob('*.csv')}),indent=2))
if __name__=='__main__':main()
