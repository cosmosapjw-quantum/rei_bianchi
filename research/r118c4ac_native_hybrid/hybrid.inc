// C4AC: source-owned photon block for the actual implicit Newton correction.
// The remaining source is evaluated with the original spectral FF/Compton owner.
fn c4ac_photo(&self,x:[f64;4],dt:f64)->Result<([f64;4],[[f64;4];4]),ForwardError>{
    let nh=self.n_h0_cm3/self.a.powi(3);let nhe=self.n_he0_cm3/self.a.powi(3);
    if !(nh>0.&&nhe>0.){return Err(err("C4AC_HE_DOMAIN"))}
    let a=[nh*(1.-x[0]),nhe*(1.-x[1]-x[2]),nhe*x[1]];
    let da=[[-nh,0.,0.,0.],[0.,-nhe,-nhe,0.],[0.,nhe,0.,0.]];
    let mut out=[0.;13];let mut j=[[0.;3];13];
    let mut add=|p:&PreparedAbsorption,scheme:u8|->Result<(),ForwardError>{
        let s=p.c4i_summary(a,nh,dt,scheme)?;let t=p.c4i_tangent(a,nh,dt,scheme);
        for i in 0..13{out[i]+=s[i];for k in 0..3{j[i][k]+=t[i][k];}}Ok(())
    };
    add(&self.prepared,if self.birth.is_some(){1}else{0})?;
    if let Some(p)=&self.birth{add(p,2)?;}
    if let Some(p)=&self.prepared_above{add(p,if self.birth_above.is_some(){1}else{0})?;}
    if let Some(p)=&self.birth_above{add(p,2)?;}
    if let Some(p)=&self.prepared_middle{add(p,if self.birth_middle.is_some(){1}else{0})?;}
    if let Some(p)=&self.birth_middle{add(p,2)?;}
    let f=nh/nhe;
    let g=[out[8],f*(out[9]-out[10]),f*out[10],out[12]];
    let mut jac=[[0.;4];4];
    for l in 0..4{
        let d:[f64;4]=[8,9,10,12].map(|i|(0..3).map(|k|j[i][k]*da[k][l]).sum());
        jac[0][l]=d[0];jac[1][l]=f*(d[1]-d[2]);jac[2][l]=f*d[2];jac[3][l]=d[3];
    }
    if g.iter().chain(jac.iter().flatten()).any(|z|!z.is_finite()){return Err(err("C4AC_PHOTO_NONFINITE"));}
    Ok((g,jac))
}
fn c4ac_nonphoto(&self,r:&IgmPointRhs,dt:f64)->[f64;4]{
    let nh=self.n_h0_cm3/self.a.powi(3);let nhe=self.n_he0_cm3/self.a.powi(3);
    let d:[f64;3]=std::array::from_fn(|i|r.ci_events_cm3_s[i]-r.rr_events_cm3_s[i]-if i==1{r.dr_events_cm3_s}else{0.});
    let sink=r.ci_thermal_sink_erg_cm3_s.iter().sum::<f64>()+r.rr_thermal_sink_erg_cm3_s.iter().sum::<f64>()+r.dr_thermal_sink_erg_cm3_s+r.ce_thermal_sink_erg_cm3_s.iter().sum::<f64>()+r.freefree_thermal_sink_erg_cm3_s;
    [dt*d[0]/nh,dt*(d[1]-d[2])/nhe,dt*d[2]/nhe,dt*(r.cmb_to_gas_erg_cm3_s-sink)/(nh*HHeModel::controlled_fixture().ev_erg)]
}
fn c4ac_nonphoto_residual(&self,x:[f64;4],dt:f64,r:&IgmPointRhs)->Result<[f64;4],ForwardError>{
    let g=self.c4ac_nonphoto(r,dt);let old=[self.gas.fractions[0],self.gas.fractions[1],self.gas.fractions[2],w_erg_per_h_to_ev(self.gas.w_erg_per_h)?];
    Ok(std::array::from_fn(|i|x[i]-old[i]-g[i]))
}
