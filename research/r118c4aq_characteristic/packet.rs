use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path,io::{Write,BufWriter}};
fn main(){
 let a:Vec<String>=env::args().collect();assert_eq!(a.len(),6);
 let cfg=DriverConfig::read(&fs::read_to_string(&a[1]).unwrap()).unwrap();let(d,_)=Driver::new(cfg).unwrap();
 let s=d.read_checkpoint(Path::new(&a[2])).unwrap();assert_eq!(compiled_identity().as_bytes(),fs::read(&a[3]).unwrap().as_slice());
 let o=Path::new(&a[5]);let mut out=BufWriter::new(fs::File::create(o.join(format!("{}_PACKETS.csv",a[4]))).unwrap());let mut st=BufWriter::new(fs::File::create(o.join(format!("{}_STAGES.csv",a[4]))).unwrap());
 writeln!(out,"case,span,split,lane,source_subdivisions,packets,a_end,N0,U0,N,U,source_N,source_U,boundary_N,boundary_U,work,photo_HI,photo_HeI,photo_HeII,absorbed_U,heat,Gamma_HI,Gamma_HeI,Gamma_HeII,N_defect,U_defect,native_event_defect").unwrap();
 writeln!(st,"case,span,split,step,a_mid,a_end,dt,xHII,xHeII,xHeIII,source_rate,stock_replay_error").unwrap();
 for split in [16,32,64,128]{d.c4aq_run(&s,&a[4],64,split,&mut out,&mut st).unwrap();out.flush().unwrap();st.flush().unwrap();eprintln!("{} split {}",a[4],split);}
}
