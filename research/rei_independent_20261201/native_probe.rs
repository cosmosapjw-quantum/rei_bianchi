
use rei_microphysics::axbi_driver::{Driver,DriverConfig,DriverState,compiled_identity};
use std::{fs,io::{BufWriter,Write},path::{Path,PathBuf},time::Instant};
type R<T>=Result<T,Box<dyn std::error::Error>>;
const A0:f64=0.1506;
const A1:f64=0.1517;
const HEADER:&str="a,time_s,xHII,xHeII,xHeIII,xe,T,N,U,J1,J2,GammaH,GammaHeI,GammaHeII,heatH,heatHeI,heatHeII,boundaryN,boundaryU,photonWork,sourceN,sourceU,absorbedN,Nres,Ures";
fn writevec(w:&mut impl Write,tag:&str,v:&[f64])->R<()> {
    write!(w,"{}",tag)?;for x in v {write!(w,",{:.17e}",x)?;}writeln!(w)?;Ok(())
}
fn cfg(root:&Path,case:&str)->R<Driver>{
    let c=DriverConfig::read(&fs::read_to_string(root.join(format!("{case}_start_config.cfg")))?)?;
    let (d,_)=Driver::new(c)?;Ok(d)
}
fn parent(root:&Path,case:&str)->R<(Driver,DriverState)>{
    let d=cfg(root,case)?;
    assert_eq!(compiled_identity(),fs::read_to_string(root.join(format!("{case}_start_source_identity.txt")))?);
    let s=d.read_checkpoint(&root.join(format!("{case}_checkpoint.end.txt")))?;
    Ok((d,s))
}
fn cap(start:Instant,k:usize,c:usize)->R<()>{
    if start.elapsed().as_secs_f64()>190.||k>240000||c>5_000_000{return Err("diagnostic cap reached".into())} Ok(())
}
fn single(d:&Driver,mut s:DriverState,end:f64,target:f64,w:&mut impl Write)->R<(DriverState,usize,usize,usize)>{
    let start=Instant::now();let mut h=s.next_dln_a;
    let mut count=0usize;let mut accepted=0;let mut rejected=0;
    writevec(w,"0,0,0",&d.independent_obs(&s)?)?;
    while s.a<end{
        cap(start,accepted+rejected,count)?;
        let to=(s.a*h.exp()).min(end);
        let (_,half,e)=d.independent_trial(&s,to,&mut count)?;
        if e<target && e<2e-4{
            s=half;accepted+=1;
            if e<target*0.25{h=(h*2.).min(0.005);}
            s.next_dln_a=h;
            writevec(w,&format!("{accepted},{count},{e:.17e}"),&d.independent_obs(&s)?)?;
        }else{rejected+=1;h*=0.5;if h<1e-10{return Err("step floor".into())}}
    }
    d.validate(&s,1e-8)?;w.flush()?;Ok((s,accepted,rejected,count))
}
fn prepare(root:&Path,out:&Path,case:&str)->R<()>{
    let (d,s)=parent(root,case)?;
    assert!(s.a<A0);
    let mut hist=BufWriter::new(fs::File::create(out.join(format!("{case}_anchor.csv")))?);
    writeln!(hist,"step,rhs,metric,{HEADER}")?;
    let (s,n,r,c)=single(&d,s,A0,d.config.local_target,&mut hist)?;
    let path=out.join(format!("{case}_anchor.txt"));d.save_checkpoint(&path,&s)?;
    // Readback with original owner and compare state, not only file bytes.
    let x=d.read_checkpoint(&path)?;
    assert_eq!(x.photons,s.photons);assert_eq!(x.gas.fractions,s.gas.fractions);
    println!("ANCHOR {case} accepted={n} rejected={r} rhs={c} a={:.17e}",s.a);
    let mut f=BufWriter::new(fs::File::create(out.join(format!("{case}_regrid.csv")))?);
    writeln!(f,"mode,{HEADER}")?;writevec(&mut f,"base",&d.independent_obs(&s)?)?;
    let mut sf=BufWriter::new(fs::File::create(out.join(format!("{case}_source.csv")))?);
    writeln!(sf,"mode,N,U,sigmaH,sigmaHeI,sigmaHeII,heatH,heatHeI,heatHeII")?;
    writevec(&mut sf,"base",&d.independent_source_moments()?)?;
    let mut g=BufWriter::new(fs::File::create(out.join(format!("{case}_geometry.csv")))?);
    writeln!(g,"mode,N,U,boundaryN,boundaryU,J2,sigmaH,sigmaHeI,sigmaHeII,heat_sum,E2,work")?;
    writevec(&mut g,"base_exact",&d.independent_exact_geometry(&s,A1)?)?;
    for n in [1,16,128,1024]{writevec(&mut g,&format!("base_{n}"),&d.independent_discrete_geometry(&s,A1,n)?)?;}
    for (name,ne,nmu,ns) in [("E32",32,8,16),("E64",64,8,16),("S32",16,8,32),("E32S32",32,8,32),("A16",16,16,16),("A32",16,32,16)]{
        let (p,t)=d.independent_regrid(&s,ne,nmu,ns)?;
        writevec(&mut f,name,&p.independent_obs(&t)?)?;
        writevec(&mut sf,name,&p.independent_source_moments()?)?;
        if name.starts_with("E") && ns==16{
            writevec(&mut g,&format!("{name}_exact"),&p.independent_exact_geometry(&t,A1)?)?;
            for n in [1,16,128,1024]{writevec(&mut g,&format!("{name}_{n}"),&p.independent_discrete_geometry(&t,A1,n)?)?;}
        }
        println!("REGRID {case} {name} PASS");
    }
    f.flush()?;sf.flush()?;g.flush()?;Ok(())
}
fn load(root:&Path,out:&Path,case:&str,ne:usize,nmu:usize,ns:usize)->R<(Driver,DriverState)>{
    let d=cfg(root,case)?;let s=d.read_checkpoint(&out.join(format!("{case}_anchor.txt")))?;
    if ne==16 && nmu==8 && ns==16{Ok((d,s))}else{Ok(d.independent_regrid(&s,ne,nmu,ns)?)}
}
fn pair(root:&Path,out:&Path,name:&str,ne:usize,nmu:usize,ns:usize,target:f64,paired:bool)->R<()>{
    let (z,mut s)=load(root,out,"ZERO",ne,nmu,ns)?;
    let (p,mut t)=load(root,out,"PLUS",ne,nmu,ns)?;
    assert_eq!(s.a,t.a);assert_eq!(s.a,A0);
    let start=Instant::now();let mut h=s.next_dln_a.min(t.next_dln_a);
    let mut cz=0;let mut cp=0;let mut ac=0;let mut rej=0;
    let mut f=BufWriter::new(fs::File::create(out.join(format!("pair_{name}.csv")))?);
    let mut head=vec!["step".to_string(),"rhs_Z".into(),"rhs_P".into(),"metric_Z".into(),"metric_P".into(),"paired_local".into()];
    for pref in ["Z","P"]{head.extend(HEADER.split(',').map(|x|format!("{pref}_{x}")));}
    writeln!(f,"{}",head.join(","))?;
    let mut o=z.independent_obs(&s)?;o.extend(p.independent_obs(&t)?);writevec(&mut f,"0,0,0,0,0,0",&o)?;
    while s.a<A1{
        cap(start,ac+rej,cz+cp)?;
        let end=(s.a*h.exp()).min(A1);
        let (zf,zh,ez)=z.independent_trial(&s,end,&mut cz)?;
        let (pf,ph,ep)=p.independent_trial(&t,end,&mut cp)?;
        let pe=(0..3).map(|i|{
            let a=pf.gas.fractions[i]-zf.gas.fractions[i];
            let b=ph.gas.fractions[i]-zh.gas.fractions[i];
            (a-b).abs()/b.abs().max(1e-7)
        }).fold(0f64,f64::max);
        if ez.max(ep)<target && ez.max(ep)<2e-4 && (!paired||pe<0.002){
            s=zh;t=ph;ac+=1;
            let mut o=z.independent_obs(&s)?;o.extend(p.independent_obs(&t)?);
            writevec(&mut f,&format!("{ac},{cz},{cp},{ez:.17e},{ep:.17e},{pe:.17e}"),&o)?;
            if ez.max(ep)<target*0.25 && (!paired||pe<0.0005){h=(2.*h).min(0.005);}
        }else{rej+=1;h*=0.5;if h<1e-10{return Err("paired floor".into())}}
    }
    f.flush()?;z.validate(&s,1e-8)?;p.validate(&t,1e-8)?;
    println!("PAIR {name} accepted={ac} rejected={rej} rhs_Z={cz} rhs_P={cp} seconds={:.6}",start.elapsed().as_secs_f64());Ok(())
}
fn main()->R<()> {
    let a:Vec<String>=std::env::args().collect();
    let root=PathBuf::from(&a[1]);let out=PathBuf::from(&a[2]);fs::create_dir_all(&out)?;
    match a[3].as_str(){
        "prepare"=>prepare(&root,&out,&a[4]),
        "single"=>{
            let case=&a[4];let (d,s)=load(&root,&out,case,16,8,16)?;
            let mut f=BufWriter::new(fs::File::create(out.join(format!("{case}_independent.csv")))?);
            writeln!(f,"step,rhs,metric,{HEADER}")?;
            let (_,n,r,c)=single(&d,s,A1,d.config.local_target,&mut f)?;
            println!("SINGLE {case} accepted={n} rejected={r} rhs={c}");Ok(())
        },
        "pair"=>pair(&root,&out,&a[4],a[5].parse()?,a[6].parse()?,a[7].parse()?,a[8].parse()?,a[9]=="1"),
        _=>Err("mode".into())
    }
}
