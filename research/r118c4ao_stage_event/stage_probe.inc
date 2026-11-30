
impl Driver {
    fn c4ao_gamma(&self,s:&DriverState,nh:f64)->f64 {
        let c=HHeModel::controlled_fixture();
        let ne=self.energies.len();
        let mut g=0.0;
        for (i,&stock) in s.photons.iter().enumerate() {
            g+=c.c_cm_s*nh*self.signature[i%ne][0]*stock;
        }
        g
    }
    pub fn c4ao_stage_probe(&self,old:&DriverState,to:f64,counter:&mut usize)->Result<(DriverState,[f64;13]),ForwardError> {
        let mut s=old.clone();
        let mid=(old.a*to).sqrt();
        let t0=self.background.point_at_scale(old.a)?.time_s;
        let t1=self.background.point_at_scale(to)?.time_s;
        let dt=t1-t0;
        let start=(1.0-old.gas.fractions[0])*self.c4ao_gamma(old,self.n_h0_cm3/old.a.powi(3));
        self.geometry_map(&mut s,mid)?;
        self.inject(&mut s,dt)?;
        let old_count=s.ledgers.photo_events[0];
        self.chemical_stage(&mut s,dt,counter)?;
        let delta=s.ledgers.photo_events[0]-old_count;
        let xi=1.0-s.gas.fractions[0];
        let chem=xi*self.c4ao_gamma(&s,self.n_h0_cm3/s.a.powi(3));
        let density_only=xi*self.c4ao_gamma(&s,self.n_h0_cm3/to.powi(3));
        let xchem=s.gas.fractions[0];
        self.geometry_map(&mut s,to)?;
        let end=(1.0-s.gas.fractions[0])*self.c4ao_gamma(&s,self.n_h0_cm3/s.a.powi(3));
        assert_eq!(s.gas.fractions[0].to_bits(),xchem.to_bits());
        Ok((s,[old.a,mid,to,t0,t1,dt,start,chem,density_only,end,delta,xchem,old_count]))
    }
    pub fn c4ao_state_rate(&self,s:&DriverState)->f64 {
        self.c4ao_gamma(s,self.n_h0_cm3/s.a.powi(3))
    }
}
