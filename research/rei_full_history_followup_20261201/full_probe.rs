use rei_microphysics::axbi_driver::{Driver,DriverConfig,compiled_identity};
use std::{env,fs,io::{Write,BufWriter},path::Path};
fn main()->Result<(),Box<dyn std::error::Error>>{
 let a:Vec<String>=env::args().collect();assert_eq!(a.len(),9);
 let cfg=DriverConfig::read(&fs::read_to_string(&a[1])?)?;let(d,s)=Driver::new(cfg)?;
 assert_eq!(compiled_identity().as_bytes(),fs::read(&a[2])?.as_slice());
 let mut o=BufWriter::new(fs::File::create(Path::new(&a[3]))?);
 let n:usize=a[5].parse()?;let sub:usize=a[6].parse()?;let bins:usize=a[7].parse()?;let tol:f64=a[8].parse()?;
 let r=if a[4]=="packet"{d.full_packet(&s,n,sub,bins,&mut o)}else{let(p,t)=d.full_init_with_source(&s,n,sub)?;p.full_nodal(&t,tol,&mut o)};
 o.flush()?;match r{Ok(())=>{println!("FULL COMPLETE");Ok(())},Err(e)=>Err(format!("{e:?}").into())}
}
