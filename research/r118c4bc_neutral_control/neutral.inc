
impl Driver{
 pub fn bc_neutral_run(&self,initial:&DriverState,case:&str,policy:usize,out:&mut impl std::io::Write,trials:&mut impl std::io::Write)->Result<(),ForwardError>{
  let timer=std::time::Instant::now();let end=0.1517_f64;assert!(initial.a<end);
  let target=if policy==2{1.5625e-7}else{6.25e-7};
  let nt=match policy{0=>f64::INFINITY,1=>1e-4,_=>2.5e-5};
  let mut s=initial.clone();let mut count=0_usize;let mut launches=0_usize;let(mut accepted,mut rejected,mut neutral_reject)=(0_usize,0_usize,0_usize);let mut d=s.next_dln_a;
  let write_state=|o:&mut dyn std::io::Write,st:&DriverState,step:usize,cc:usize|->Result<(),ForwardError>{
   let(n,u)=self.photon_inventory(st);let(nr,ur)=self.residuals(st)?;let eos=st.gas.eos(self.n_h0_cm3/st.a.powi(3),self.n_he0_cm3/st.a.powi(3))?;
   let time=self.background.point_at_scale(st.a)?.time_s;
   writeln!(o,"{case},{policy},{step},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{cc}",st.a,time,st.gas.fractions[0],st.gas.fractions[1],st.gas.fractions[2],eos.temperature_k,n,u,nr,ur).map_err(ioerr)?;
   Ok(())
  };
  write_state(out,&s,accepted,count)?;
  while s.a<end{
   if accepted+rejected>=100_000||timer.elapsed().as_secs_f64()>180.{return Err(err("C4BC_DIAGNOSTIC_CAP"))}
   let to=(s.a*d.exp()).min(end);if to<=s.a{return Err(err("C4BC_MIN_STEP"))}let mid=(s.a*to).sqrt();if mid<=s.a||mid>=to{return Err(err("C4BC_MIDPOINT"))}
   let c0=count;let full=self.tentative(&s,to,&mut count)?;launches+=1;let first=self.tentative(&s,mid,&mut count)?;launches+=1;let half=self.tentative(&first,to,&mut count)?;launches+=1;
   let e=self.error_metric(&full,&half)?;let ne=(full.gas.fractions[0]-half.gas.fractions[0]).abs()/(1.-half.gas.fractions[0]).max(1e-8);
   let ok=e<target&&e<2e-4&&ne<nt;let nr=e<target&&ne>=nt;
   writeln!(trials,"{case},{policy},{},{:.17e},{:.17e},{:.17e},{:.17e},{},{},{},{}",accepted+rejected,s.a,to,e,ne,if ok{1}else{0},if nr{1}else{0},count-c0,count).map_err(ioerr)?;
   if ok{s=half;accepted+=1;write_state(out,&s,accepted,count)?;if e<0.25*target&&ne<0.25*nt{d=(2.*d).min(0.005);}}
   else{rejected+=1;if nr{neutral_reject+=1;}d*=0.5;}
  }
  eprintln!("C4BC_DONE {case} {policy} accepted={accepted} rejected={rejected} neutral_only_reject={neutral_reject} rhs={count} trials={launches} wall_s={:.6}",timer.elapsed().as_secs_f64());
  Ok(())
 }
}
