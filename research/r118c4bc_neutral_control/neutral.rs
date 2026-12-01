use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path,io::{Write,BufWriter}};
fn main(){
 let a:Vec<String>=env::args().collect();assert_eq!(a.len(),6);
 let cfg=DriverConfig::read(&fs::read_to_string(&a[1]).unwrap()).unwrap();let(d,_)=Driver::new(cfg).unwrap();
 let s=d.read_checkpoint(Path::new(&a[2])).unwrap();assert_eq!(compiled_identity().as_bytes(),fs::read(&a[3]).unwrap().as_slice());
 let o=Path::new(&a[5]);let mut out=BufWriter::new(fs::File::create(o.join(format!("{}_RESULT.csv",a[4]))).unwrap());let mut tr=BufWriter::new(fs::File::create(o.join(format!("{}_TRIALS.csv",a[4]))).unwrap());let mut fail=BufWriter::new(fs::File::create(o.join(format!("{}_REFUSALS.csv",a[4]))).unwrap());


 writeln!(out,"case,policy,step,a,time_s,xHII,xHeII,xHeIII,T,N,U,Nres,Ures,rhs").unwrap();
 writeln!(tr,"case,policy,comparison,a_start,a_end,original_metric,neutral_metric,accept,neutral_only_reject,rhs_delta,rhs_total").unwrap();
 writeln!(fail,"case,policy,error").unwrap();
 for pol in [0,1,2]{
  match d.bc_neutral_run(&s,&a[4],pol,&mut out,&mut tr){
    Ok(())=>eprintln!("{} policy {} complete",a[4],pol),
    Err(e)=>{writeln!(fail,"{},{},{:?}",a[4],pol,e).unwrap();eprintln!("{} policy {} refused {:?}",a[4],pol,e);}
  }
  out.flush().unwrap();tr.flush().unwrap();fail.flush().unwrap();
 }
}
