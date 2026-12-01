use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path,io::{Write,BufWriter}};
fn main(){
 let a:Vec<String>=env::args().collect();assert_eq!(a.len(),6);
 let cfg=DriverConfig::read(&fs::read_to_string(&a[1]).unwrap()).unwrap();let(d,_)=Driver::new(cfg).unwrap();
 let s=d.read_checkpoint(Path::new(&a[2])).unwrap();assert_eq!(compiled_identity().as_bytes(),fs::read(&a[3]).unwrap().as_slice());
 let o=Path::new(&a[5]);let mut out=BufWriter::new(fs::File::create(o.join(format!("{}_RESULT.csv",a[4]))).unwrap());let mut tr=BufWriter::new(fs::File::create(o.join(format!("{}_TRIALS.csv",a[4]))).unwrap());let mut fail=BufWriter::new(fs::File::create(o.join(format!("{}_REFUSALS.csv",a[4]))).unwrap());
 writeln!(out,"case,lane,mode,policy,gas_tol,rad_tol,event_tol,source_sub,source_mu,bins,split,accepted,reject,refused,trial_starts,rhs,packets,max_packets,a_end,xHII,xHeII,xHeIII,w,T,N,U,Gamma_HI,Gamma_HeI,Gamma_HeII,source_N,source_U,boundary_N,boundary_U,photo_HI,photo_HeI,photo_HeII,heat,N_defect,U_defect,photon_N_defect,photon_U_defect,event_defect,stage_event_defect,max_tau,survival_rel,compress_N_rel,compress_U_rel,compress_feature_rel,max_score,max_stock_local,total_src,source_mean,wall_s").unwrap();
 writeln!(tr,"case,lane,start_tick,step_ticks,status,score,gas_indicator,stock_indicator,event_indicator,rhs_delta,rhs_total").unwrap();
 writeln!(fail,"case,mode,policy,gas_tol,rad_tol,event_tol,split,source_sub,source_mu,bins,error").unwrap();
 fs::write(o.join(format!("{}_SELFTEST.json",a[4])),d.c4at_selftest().unwrap()).unwrap();

 // Same initial state, fixed new-source quadratures, all prior trial states cloned.
 let mut lanes=vec![
  (0,0,0.,0.,0.,4096,10008,8,30006),
  (3,0,0.,0.,0.,1024,10008,8,30006),
  (3,0,0.,0.,0.,4096,10008,8,30006),
  (3,0,0.,0.,0.,16384,10008,8,30006),
  (3,0,0.,0.,0.,32768,10008,8,30006),
  (3,0,0.,0.,0.,4096,10016,8,30006),
  (3,0,0.,0.,0.,4096,10008,16,30006),
  (3,0,0.,0.,0.,4096,10008,8,30008),
  (3,1,1e-6,0.,0.,0,10008,8,30006),
  (3,3,1e-6,1e-3,0.,0,10008,8,30006),
  (3,3,1e-6,1e-4,0.,0,10008,8,30006),
  (3,3,1e-7,1e-4,0.,0,10008,8,30006),
  (3,4,1e-6,1e-3,1e-8,0,10008,8,30006),
  (3,3,1e-6,1e-3,0.,0,10008,8,30008),
  (0,3,1e-6,1e-4,0.,0,10008,8,30006),
 ];
 for (mode,policy,tol,rt,et,split,sub,mu,bins) in lanes.drain(..){
  match std::panic::catch_unwind(std::panic::AssertUnwindSafe(||d.az_run(&s,&a[4],mode,policy,tol,rt,et,split,sub,mu,bins,&mut out,&mut tr))){
   Ok(Ok(()))=>eprintln!("{} mode {} policy {} gas {} rad {} event {} split {} q {} mu {} bins {} complete",a[4],mode,policy,tol,rt,et,split,sub,mu,bins),
   Ok(Err(e))=>{writeln!(fail,"{},{},{},{},{},{},{},{},{},{},{:?}",a[4],mode,policy,tol,rt,et,split,sub,mu,bins,e).unwrap();eprintln!("{} mode {} policy {} gas {} rad {} event {} split {} q {} mu {} bins {} refused {:?}",a[4],mode,policy,tol,rt,et,split,sub,mu,bins,e);}
   Err(_)=>{writeln!(fail,"{},{},{},{},{},{},{},{},{},{},PANIC_RETAINED",a[4],mode,policy,tol,rt,et,split,sub,mu,bins).unwrap();eprintln!("{} lane panic retained",a[4]);}
  }
  out.flush().unwrap();tr.flush().unwrap();fail.flush().unwrap();
 }
}
