
impl ResidualContext {
 fn c4ah_parts(&self,u:[f64;4],dt:f64)->Result<Vec<f64>,ForwardError>{
  let gas=IgmGasState::new([u[0],u[1],u[2]],w_ev_per_h_to_erg(u[3])?)?;
  let nh=self.n_h0_cm3/self.a.powi(3);let nhe=self.n_he0_cm3/self.a.powi(3);let c=HHeModel::controlled_fixture();
  let mut p=AxbiProvider.point(&gas,nh,nhe,0.,2.7255/self.a,crate::igm_thermal::IgmPhotoInput::default())?;
  let eos=gas.eos(nh,nhe)?;let ion=nh*u[0]+nhe*u[1]+4.*nhe*u[2];let f=4.*nhe*u[2]/ion;let tc=2.7255/self.a;
  let bb=crate::spectral_ff::blackbody_per_h(tc,nh)?;let b=p.rhs.freefree_thermal_sink_erg_cm3_s*dt/(nh*c.ev_erg);
  let clock=8.617333262145e-5*eos.temperature_k/510998.9499961642*299792458.*6.6524587051e-29*eos.electron_density_cm3*1e6*dt;
  let kin=p.rhs.ci_thermal_sink_erg_cm3_s.iter().sum::<f64>()+p.rhs.rr_thermal_sink_erg_cm3_s.iter().sum::<f64>()+p.rhs.dr_thermal_sink_erg_cm3_s+p.rhs.ce_thermal_sink_erg_cm3_s.iter().sum::<f64>();
  let k=kin*dt/(nh*c.ev_erg);let raw=self.c4ac_nonphoto(&p.rhs,dt);
  let mut sp=self.ff_spectrum.clone().ok_or(err("C4AH_SPECTRUM"))?;
  let q1=sp.advance_compton(eos.temperature_k/tc,clock/2.,bb)?;
  let q=sp.advance(eos.temperature_k,tc,f,b,bb,false)?;
  let q2=sp.advance_compton(eos.temperature_k/tc,clock/2.,bb)?;
  let new_heat=-(q1+q2)*nh*c.ev_erg/dt;let change=new_heat-p.rhs.cmb_to_gas_erg_cm3_s;
  p.rhs.cmb_to_gas_erg_cm3_s=new_heat;p.rhs.thermal_micro_erg_cm3_s+=change;p.rhs.w_dt_erg_per_h_s+=change/nh;
  p.rhs.temperature_dt_k_s+=2.*change/(3.*c.kb_erg_k*(nh+nhe+eos.electron_density_cm3));
  p.rhs.apply_ff_exchange(&gas,nh,nhe,dt,q)?;let g=self.c4ac_nonphoto(&p.rhs,dt);
  let rates=AxbiProvider.rates(eos.temperature_k)?;
  let mut out=vec![eos.temperature_k,tc,f,b,bb,clock,raw[0],raw[1],raw[2],k,q1,q.net,q2,g[0],g[1],g[2],g[3]];
  out.extend(rates.ci_cm3_s);out.extend(rates.rr_cm3_s);out.push(rates.dr_cm3_s);out.extend(rates.ce_erg);out.extend(rates.rr_cooling_erg_cm3_s);out.push(rates.dr_cooling_erg_cm3_s);out.push(rates.freefree_erg_cm3_s);
  Ok(out)
 }
 fn c4ah_capture_chain(&self,u:[f64;4],dt:f64,id:usize)->Result<(),ForwardError>{
  let nh=self.n_h0_cm3/self.a.powi(3);let nhe=self.n_he0_cm3/self.a.powi(3);
  eprintln!("C4AH_CHAIN,{id},{nh:.17e},{nhe:.17e},{dt:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{:.17e}",self.a,u[0],u[1],u[2],u[3]);
  let emit=|tag:&str,dir:usize,ep:f64,q:Vec<f64>|{let mut l=format!("{tag},{id},{dir},{ep:.17e}");for v in q{l.push_str(&format!(",{v:.17e}"));}eprintln!("{l}");};
  emit("C4AH_BASE",0,0.,self.c4ah_parts(u,dt)?);
  self.ff_spectrum.as_ref().ok_or(err("C4AH_SPECTRUM"))?.c4ah_snapshot(id);
  let s=[u[0]*(1.-u[0]),u[1]*(1.-u[1]-u[2]),u[2]*(1.-u[1]-u[2]),u[3]];
  for dir in 0..5{
   let v:[f64;4]=std::array::from_fn(|i|if dir<4{if i==dir{s[i]}else{0.}}else{[0.3,-0.2,0.4,0.5][i]*s[i]});
   eprintln!("C4AH_DIRECTION,{id},{dir},{:.17e},{:.17e},{:.17e},{:.17e}",v[0],v[1],v[2],v[3]);
   for ep in [1e-3,1e-5,1e-7]{for sign in [-1.,1.]{let e=sign*ep;let z=std::array::from_fn(|i|u[i]+e*v[i]);match self.c4ah_parts(z,dt){Ok(q)=>emit("C4AH_FD",dir,e,q),Err(err)=>eprintln!("C4AH_REFUSED,{id},{dir},{e:.17e},{err:?}")}}}
  }
  Ok(())
 }
}
