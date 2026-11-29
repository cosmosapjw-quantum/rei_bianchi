from pathlib import Path
import hashlib,tarfile,json,subprocess as sp,os,time,gzip,shutil
D=Path(__file__).resolve().parent;R=D.parents[1];Y=D.parent/'r118c4ag_spectral_jvp';E=D.parent/'r118c4n_dg_jvp';H=Path.home()/'r118c4ah_rei_native_shadow'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 arc=D.parent/'r118c4f_external_stress/NATIVE_SHADOW_SOURCE.tar.gz';bid=json.loads((E/'BUILD_ID.json').read_text());assert sha(arc)==bid['prior_archive'];assert not H.exists();H.mkdir()
 with tarfile.open(arc) as t:
  for m in t.getmembers():
   assert m.isfile() and not m.name.startswith('/') and '..' not in Path(m.name).parts
   p=H/m.name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(t.extractfile(m).read())
 for f,v in bid['changes'].items():
  src=E/v['file'];assert sha(src)==v['sha'];dst=H/f;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(src.read_bytes())
 b=json.loads((Y/'BUILD.json').read_text())
 mapping={'instrumented.rs':'bridge/src/main.rs','instrumented_dg.rs':'bridge/src/dg.rs','directed.rs':'bridge/src/directed.rs','instrumented_driver.rs':'rust/rei_microphysics/src/axbi_covariant_driver.rs','instrumented_transport.rs':'rust/rei_microphysics/src/axbi_covariant_transport.rs'}
 for f,dst in mapping.items():
  assert sha(Y/f)==b['sources'][f];shutil.copy2(Y/f,H/dst)
 driver=H/mapping['instrumented_driver.rs'];s=driver.read_text();key='    fn c4ad_partial(&self,unknown:[f64;4],dt:f64)->Result<[f64;4],ForwardError>{';assert s.count(key)==1
 insert='''
        if std::env::var_os("C4AH_CHAIN").is_some(){
            static CAP:std::sync::atomic::AtomicUsize=std::sync::atomic::AtomicUsize::new(0);
            let id=CAP.fetch_add(1,std::sync::atomic::Ordering::Relaxed);
            if [0,44,88,131].contains(&id){self.c4ah_capture_chain(unknown,dt,id)?;}
        }
'''
 driver.write_text(s.replace(key,key+insert)+(D/'chain_capture.inc').read_text());shutil.copy2(driver,D/'instrumented_driver.rs')
 ff=H/'rust/rei_microphysics/src/spectral_ff.rs';assert sha(ff)==b['spectral_original_sha'];ff.write_text((Y/'spectral_ff_instrumented.rs').read_text()+'''
impl SpectralFf {
 pub(crate) fn c4ah_snapshot(&self,id:usize){
  eprintln!("C4AH_GRID,{id},{:.17e},{}",self.dl,self.x.len());
  for i in 0..self.x.len(){eprintln!("C4AH_NODE,{id},{i},{:.17e},{:.17e},{:.17e}",self.x[i],self.delta[i],self.c3o_cov[i]);}
 }
}
''');shutil.copy2(ff,D/'instrumented_spectral.rs');shutil.copy2(Y/'VIGILODE_LICENSE.txt',D/'VIGILODE_LICENSE.txt')
 env=os.environ|dict(CARGO_BUILD_JOBS='2',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',C4N_CAPTURE='1',R118C4M_TRACE='1',C4Z_STABLE_WORK='1')
 cmd=['cargo','build','--offline','--release','--manifest-path',str(H/'bridge/Cargo.toml'),'--bin','c3x_dg_bridge']
 st=time.monotonic()
 with (D/'BUILD.log').open('w') as f:rc=sp.run(cmd,env=env,stdout=f,stderr=sp.STDOUT,timeout=420).returncode
 assert rc==0,rc
 exe=H/'bridge/target/release/c3x_dg_bridge';cfg=D.parent/'r118c4m_coupled_stage/base.cfg';out=H/'capture';cmd2=[str(exe),str(cfg),str(out),'1024','129','4','4','19.99995','on','fine','mean','0','0']
 env.update(C4AC_HYBRID='1',C4AD_FACTORED='1',C4AE_FUSED='1',C4AF_EVENT_ONLY='1',R118C4K_MOVING='1',C4AD_CUT='1',C4AE_COMMON='1',C4AF_ADAPTIVE='1',C4AH_CHAIN='1')
 with (D/'capture_NATIVE.log').open('w') as f:rc=sp.run(cmd2,env=env,stdout=f,stderr=sp.STDOUT,timeout=480).returncode
 assert rc==0,rc
 files={}
 for f in sorted(out.glob('*')):
  if f.is_file():shutil.copy2(f,D/('capture_'+f.name));files[f.name]=sha(f)
 parity={f:sha(D/('capture_'+f))==sha(Y/('capture_'+f)) for f in ['RETURN.txt','stock.csv','matter.csv','history.csv','external.csv']};assert all(parity.values()),parity
 (D/'NATIVE_BINARY.gz').write_bytes(gzip.compress(exe.read_bytes(),mtime=0))
 data=dict(build=cmd,command=cmd2,exit=rc,seconds=time.monotonic()-st,archive_sha=sha(arc),prior_build_sha=sha(Y/'BUILD.json'),sources={f:sha(D/f) for f in ['chain_capture.inc','instrumented_driver.rs','instrumented_spectral.rs']},binary_sha=sha(exe),cfg_sha=sha(cfg),files=files,baseline_byte_parity=parity)
 (D/'BUILD.json').write_text(json.dumps(data,indent=2)+'\n');print(json.dumps(data,indent=2))
if __name__=='__main__':main()
