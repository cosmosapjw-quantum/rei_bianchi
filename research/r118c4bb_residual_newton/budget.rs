use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path,io::{Write,BufWriter}};
fn main(){
 let a:Vec<String>=env::args().collect();assert_eq!(a.len(),6);
 let cfg=DriverConfig::read(&fs::read_to_string(&a[1]).unwrap()).unwrap();let(d,_)=Driver::new(cfg).unwrap();
 let s=d.read_checkpoint(Path::new(&a[2])).unwrap();assert_eq!(compiled_identity().as_bytes(),fs::read(&a[3]).unwrap().as_slice());
 let o=Path::new(&a[5]);let mut out=BufWriter::new(fs::File::create(o.join(format!("{}_RESULT.csv",a[4]))).unwrap());let mut tr=BufWriter::new(fs::File::create(o.join(format!("{}_TRIALS.csv",a[4]))).unwrap());let mut fail=BufWriter::new(fs::File::create(o.join(format!("{}_REFUSALS.csv",a[4]))).unwrap());

 writeln!(out,"case,lane,mode,policy,split,rhs,packets,ledger_pass,a_end,xHII,xHeII,xHeIII,w,T,N,U,Gamma_HI,Gamma_HeI,Gamma_HeII,source_N,source_U,boundary_N,boundary_U,photo_HI,photo_HeI,photo_HeII,heat,N_defect,U_defect,photon_N_defect,photon_U_defect,signed_residual,gross_residual,allocated,max_ratio,max_norm,unexplained_U,wall_s").unwrap();
 writeln!(tr,"case,lane,step,a,dt,rx,ry,rz,rw,signed,gross,budget,norm,rhs").unwrap();
 writeln!(fail,"case,mode,policy,split,error").unwrap();
 fs::write(o.join(format!("{}_SELFTEST.json",a[4])),d.c4at_selftest().unwrap()).unwrap();
 let mut lanes=Vec::new();for split in [1024,4096]{for mode in [0,3]{for policy in [0,1,2]{lanes.push((mode,policy,split));}}}
 lanes.extend([(3,1,16384),(3,1,32768)]);
 for (mode,policy,split) in lanes{
   match std::panic::catch_unwind(std::panic::AssertUnwindSafe(||d.bb_run(&s,&a[4],mode,policy,split,&mut out,&mut tr))){
     Ok(Ok(()))=>eprintln!("{} mode {} policy {} split {} complete",a[4],mode,policy,split),
     Ok(Err(e))=>{writeln!(fail,"{},{},{},{},{:?}",a[4],mode,policy,split,e).unwrap();eprintln!("{} lane refused {:?}",a[4],e);},
     Err(_)=>{writeln!(fail,"{},{},{},{},PANIC",a[4],mode,policy,split).unwrap();eprintln!("{} lane panic retained",a[4]);}
   }
   out.flush().unwrap();tr.flush().unwrap();fail.flush().unwrap();
 }
}
