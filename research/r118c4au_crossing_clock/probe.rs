use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,path::Path,io::{Write,BufWriter}};
fn main(){
 let a:Vec<String>=env::args().collect();assert_eq!(a.len(),6);
 let cfg=DriverConfig::read(&fs::read_to_string(&a[1]).unwrap()).unwrap();
 let(d,_)=Driver::new(cfg).unwrap();let s=d.read_checkpoint(Path::new(&a[2])).unwrap();
 assert_eq!(compiled_identity().as_bytes(),fs::read(&a[3]).unwrap().as_slice());
 let o=Path::new(&a[5]);
 let mut out=BufWriter::new(fs::File::create(o.join(format!("{}_PREFLIGHT.csv",a[4]))).unwrap());
 writeln!(out,"case,lane,sub,span,eps,a0,a1,pairs,split,eligible,eligible_split,min_cross_weight_sum").unwrap();
 d.au_probe(&s,&a[4],&mut out).unwrap();out.flush().unwrap();
 if a[4]=="ZERO"{
 let mut f=BufWriter::new(fs::File::create(o.join("SOURCE_MOMENTS.csv")).unwrap());
 writeln!(f,"lane,sub,norm,E,E2,HI,HeI,HeII,heatHI,heatHeI,heatHeII").unwrap();
 d.au_source_moments(&mut f).unwrap();f.flush().unwrap();
 }
}