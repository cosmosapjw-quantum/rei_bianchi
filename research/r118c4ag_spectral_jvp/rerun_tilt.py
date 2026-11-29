"""Incremental actual native rerun after descending-node range correction."""
from pathlib import Path
import hashlib,json,subprocess as sp,os,time,gzip,shutil
D=Path(__file__).resolve().parent;H=Path.home()/'r118c4ag_native_shadow'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 j=json.loads((D/'BUILD_FIRST.json').read_text());src=H/'rust/rei_microphysics/src/axbi_covariant_transport.rs';assert sha(src)==j['sources']['instrumented_transport.rs'];shutil.copy2(D/'instrumented_transport.rs',src)
 env=os.environ.copy();env.update(CARGO_BUILD_JOBS='3',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',C4N_CAPTURE='1',R118C4M_TRACE='1',C4Z_STABLE_WORK='1',C4AC_HYBRID='1',C4AD_FACTORED='1',C4AE_FUSED='1',C4AF_EVENT_ONLY='1',R118C4K_MOVING='1',C4AD_CUT='1',C4AE_COMMON='1',C4AF_ADAPTIVE='1',C4AG_SPEC='1',C4AG_TILT='1')
 with (D/'BUILD_REPAIR.log').open('w') as f:rc=sp.run(j['build'],env=env,stdout=f,stderr=sp.STDOUT,timeout=420).returncode
 assert rc==0
 exe=H/'bridge/target/release/c3x_dg_bridge';out=H/'capture_fixed';assert not out.exists()
 cmd=j['rows'][0]['cmd'].copy();cmd[2]=str(out);st=time.monotonic()
 with (D/'capture_NATIVE.log').open('w') as f:rc=sp.run(cmd,env=env,stdout=f,stderr=sp.STDOUT,timeout=480).returncode
 assert rc==0
 files={}
 for f in sorted(out.glob('*')):
  if f.is_file():shutil.copy2(f,D/('capture_'+f.name));files[f.name]=sha(f)
 assert len(files)==6 and all(files[k]==j['rows'][0]['files'][k] for k in files if k!='source.txt')
 (D/'NATIVE_BINARY.gz').write_bytes(gzip.compress(exe.read_bytes(),mtime=0));j['sources']['instrumented_transport.rs']=sha(src);j['binary_sha']=sha(exe);j['rows']=[dict(case='capture_fixed',exit=rc,seconds=time.monotonic()-st,files=files,cmd=cmd)];j['first_build_sha']=sha(D/'BUILD_FIRST.json');(D/'BUILD.json').write_text(json.dumps(j,indent=2)+'\n');print(j['rows'],flush=True)
if __name__=='__main__':main()
