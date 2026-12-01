// Read-only original source owner; fresh initial data and independently instrumented trajectory.
// Output accepted steps only, with actual cumulative first-law and photon ledgers.
impl Driver {
 pub fn full_packet(&self, initial:&DriverState, split:usize, sub:usize,bins:usize, out:&mut impl Write)->Result<(),ForwardError>{
  let start=Instant::now();let to=1./(1.+self.config.end_zbar);let ln=(to/initial.a).ln();
  let mut s=self.az_init(initial,sub)?;let mut chem=self.clone();let mut counter=0;
  let(n0,u0,_)=s.l.inventory();
  let initial_w=w_erg_per_h_to_ev(initial.gas.w_erg_per_h)?;
  let initial_bind=self.binding(&initial.gas);
  writeln!(out,"a,time_s,xHII,xHeII,xHeIII,xe,T,N,U,GammaH,GammaHeI,GammaHeII,sourceN,sourceU,boundaryN,boundaryU,work,photoH,photoHeI,photoHeII,heat,Nres,Ures,photNres,photUres,packets,max_feature_rel,rhs").map_err(ioerr)?;
  for k in 0..=split {
    if k>0 {
      if start.elapsed().as_secs_f64()>180.||counter>5_000_000{return Err(err("FULL_PACKET_RESOURCE_CAP"))}
      let a=if k==split{to}else{initial.a*(ln*k as f64/split as f64).exp()};
      s=self.az_step(&s,a,3,bins,&mut chem,&mut counter)?;
    }
    let obs=self.az_observables(&s)?;let(n,u,pcount)=s.l.inventory();let l=&s.l.ledger;let nh=self.n_he0_cm3/self.n_h0_cm3;
    let dthermal=w_erg_per_h_to_ev(s.s.gas.w_erg_per_h)?-initial_w;let dbind=self.binding(&s.s.gas)-initial_bind;
    let absorbed=s.s.ledgers.absorbed_n-initial.ledgers.absorbed_n;
    let nd=n-n0+absorbed+l.boundary_n-l.source_n;
    let ed=dthermal+dbind+u-u0+(s.s.ledgers.escaped_u-initial.ledgers.escaped_u)+l.boundary_u+(s.s.ledgers.thermal_work-initial.ledgers.thermal_work)+l.work-l.source_u-(s.s.ledgers.cmb_input-initial.ledgers.cmb_input);
    let pn=n-n0+l.events.iter().sum::<f64>()+l.boundary_n-l.source_n;
    let pu=u-u0+l.absorbed_u+l.boundary_u+l.work-l.source_u;
    // Preserve existing final gate at every output, no relaxed energy tolerance.
    if nd.abs()>=1e-8*(n0+l.source_n).max(1.)||ed.abs()>=1e-8*(u0+l.source_u).max(1.) {
      eprintln!("FULL_LEDGER_REFUSED k={k} a={} Ndef={nd} Udef={ed}",s.s.a);return Err(err("FULL_PACKET_LEDGER"))
    }
    let vals=[s.s.a,self.background.point_at_scale(s.s.a)?.time_s,obs[0],obs[1],obs[2],obs[0]+nh*(obs[1]+2.*obs[2]),obs[4],n,u,obs[7],obs[8],obs[9],l.source_n,l.source_u,l.boundary_n,l.boundary_u,l.work,l.events[0],l.events[1],l.events[2],l.heat,nd,ed,pn,pu,pcount as f64,s.forecast.forecast_feature,counter as f64];
    for (j,v) in vals.iter().enumerate(){if j>0{write!(out,",").map_err(ioerr)?;}write!(out,"{v:.17e}").map_err(ioerr)?;}writeln!(out).map_err(ioerr)?;
    if k%128==0||k==split{out.flush().map_err(ioerr)?;}
    if k%1024==0||k==split{eprintln!("PACKET step={k}/{split} a={:.9} x={:.9} T={:.4} n={pcount} rhs={counter}",s.s.a,obs[0],obs[4]);}
  }
  assert_eq!(s.s.a,to);assert!(s.max_stock_err==0.&&s.forecast.survival_rel<2e-12&&s.l.packets.iter().flatten().all(|p|p.0>=13.6&&p.1>=0.));
  Ok(())
 }
 pub fn full_nodal(&self, initial:&DriverState, target:f64, out:&mut impl Write)->Result<(),ForwardError>{
  let mut s=initial.clone();let end=1./(1.+self.config.end_zbar);let mut h=1e-4_f64;let mut count=0;let mut acc=0;let mut reject=0;let start=Instant::now();
  writeln!(out,"step,rhs,reject,metric,a,time_s,xHII,xHeII,xHeIII,xe,T,N,U,J1,J2,GammaH,GammaHeI,GammaHeII,heatH,heatHeI,heatHeII,boundaryN,boundaryU,photonWork,sourceN,sourceU,absorbedN,Nres,Ures").map_err(ioerr)?;
  let mut metric=0.;
  loop {
    // All accepted states carry original validation, independent of output cadence.
    self.validate(&s,1e-8)?;
    if acc%16==0||s.a==end {
      write!(out,"{acc},{count},{reject},{metric:.17e}").map_err(ioerr)?;
      for v in self.independent_obs(&s)?{write!(out,",{v:.17e}").map_err(ioerr)?;}
      writeln!(out).map_err(ioerr)?;if acc%1024==0||s.a==end{out.flush().map_err(ioerr)?;eprintln!("NODAL step={acc} a={:.9} x={:.9} rhs={count}",s.a,s.gas.fractions[0]);}
    }
    if s.a==end{break}
    if start.elapsed().as_secs_f64()>180.||count>5_000_000||acc+reject>300000{return Err(err("FULL_NODAL_RESOURCE_CAP"))}
    let to=(s.a*h.exp()).min(end);
    match self.independent_trial(&s,to,&mut count){
     Ok((_,half,e)) if e<target&&e<2e-4=>{s=half;acc+=1;metric=e;if e<target*0.25{h=(h*2.).min(0.005);}},
     Ok(_)|Err(_)=>{reject+=1;h*=0.5;if h<1e-10{return Err(err("FULL_NODAL_STEP_FLOOR"))}}
    }
  }
  Ok(())
 }
 pub fn full_init_with_source(&self,s:&DriverState,ne:usize,ns:usize)->Result<(Driver,DriverState),ForwardError>{self.independent_regrid(s,ne,8,ns)}
}
