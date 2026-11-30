from pathlib import Path
import hashlib,tarfile,json,subprocess as sp,os,time,gzip,shutil
D=Path(__file__).resolve().parent;Y=D.parent/'r118c4aj_branch_newton';A=D.parent/'r118c4ag_spectral_jvp';E=D.parent/'r118c4n_dg_jvp';H=Path.home()/'r118c4ak_rei_native_shadow'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def main():
 arc=D.parent/'r118c4f_external_stress/NATIVE_SHADOW_SOURCE.tar.gz';bid=json.loads((E/'BUILD_ID.json').read_text());assert sha(arc)==bid['prior_archive'];assert not H.exists();H.mkdir()
 with tarfile.open(arc) as t:
  for m in t.getmembers():
   assert m.isfile() and not m.name.startswith('/') and '..' not in Path(m.name).parts
   p=H/m.name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(t.extractfile(m).read())
 for f,v in bid['changes'].items():
  src=E/v['file'];assert sha(src)==v['sha'];dst=H/f;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(src.read_bytes())
 ag=json.loads((A/'BUILD.json').read_text());aj=json.loads((Y/'BUILD.json').read_text())
 for f,dst in {'instrumented_dg.rs':'bridge/src/dg.rs','directed.rs':'bridge/src/directed.rs','instrumented_transport.rs':'rust/rei_microphysics/src/axbi_covariant_transport.rs'}.items():
  assert sha(A/f)==ag['sources'][f];shutil.copy2(A/f,H/dst)
 for f,dst in [('instrumented.rs','bridge/src/main.rs'),('instrumented_driver.rs','rust/rei_microphysics/src/axbi_covariant_driver.rs'),('instrumented_spectral.rs','rust/rei_microphysics/src/spectral_ff.rs')]:
  assert sha(Y/f)==aj['sources'][f];assert f=='instrumented.rs' or sha(D/f)==sha(Y/f);shutil.copy2(D/f,H/dst)
 env=os.environ|aj['env']
 for k in ['C4N_CAPTURE','R118C4M_TRACE','C4AI_COMPARE','C4AI_ANALYTIC','C4AH_CHAIN','C4AJ_HOT_PROBE']:env.pop(k,None)
 cmd=['cargo','build','--offline','--release','--manifest-path',str(H/'bridge/Cargo.toml'),'--bin','c3x_dg_bridge'];st=time.monotonic()
 with (D/'BUILD.log').open('w') as f:rc=sp.run(cmd,env=env,stdout=f,stderr=sp.STDOUT,timeout=480).returncode
 assert rc==0,rc
 exe=H/'bridge/target/release/c3x_dg_bridge';cfg=D.parent/'r118c4m_coupled_stage/base.cfg';(D/'NATIVE_BINARY.gz').write_bytes(gzip.compress(exe.read_bytes(),mtime=0))
 put(D/'BUILD.json',dict(command=cmd,seconds=time.monotonic()-st,archive_sha=sha(arc),prior_build_sha=sha(Y/'BUILD.json'),source_sha=sha(D/'instrumented.rs'),binary_sha=sha(exe),cfg_sha=sha(cfg),env=aj['env']))
 rows=[]
 for case,more in [('control8',{}),('analytic8',dict(C4AI_ANALYTIC='1'))]:
  cmd=[str(exe),str(cfg),str(H/case),'1024','129','4','8','19.99990','on','fine','mean','0','0'];st=time.monotonic();tim=D/(case+'_time.txt')
  with (D/(case+'_NATIVE.log')).open('w') as f:rc=sp.run(['/usr/bin/time','-v','-o',str(tim),*cmd],env=env|more,stdout=f,stderr=sp.STDOUT,timeout=480).returncode
  files={}
  for f in sorted((H/case).glob('*')):
   if f.is_file():shutil.copy2(f,D/(case+'_'+f.name));files[f.name]=sha(f)
  rows.append(dict(case=case,command=cmd,exit=rc,seconds=time.monotonic()-st,files=files,time_sha=sha(tim),extra_env=more))
  put(D/'BENCH.json',dict(rows=rows,build_sha=sha(D/'BUILD.json'),scope='matched 8-step native diagnostic; original physics and target unchanged'))
  print(rows[-1],flush=True)
if __name__=='__main__':main()
