
impl Driver {
    pub fn c4ao_boundary_probe(&self,old:&DriverState,to:f64,counter:&mut usize)->Result<(DriverState,[f64;11]),ForwardError> {
        let mut s=old.clone();
        let mid=(old.a*to).sqrt();
        let dt=self.background.point_at_scale(to)?.time_s-self.background.point_at_scale(old.a)?.time_s;
        self.geometry_map(&mut s,mid)?;
        self.inject(&mut s,dt)?;
        self.chemical_stage(&mut s,dt,counter)?;
        let c=HHeModel::controlled_fixture();
        let ne=self.energies.len();
        let g0=self.background.point_at_scale(s.a)?.geometry()?;
        let g1=self.background.point_at_scale(to)?.geometry()?;
        let f=(1.0-s.gas.fractions[0])*c.c_cm_s*self.n_h0_cm3/to.powi(3);
        let before=(1.0-s.gas.fractions[0])*self.c4ao_gamma(&s,self.n_h0_cm3/to.powi(3));
        let mut boundary=0.0;let mut interior=0.0;
        let mut bn=0.0;let mut first_node=0.0;let mut first_node_rate=0.0;
        let mut sigma_remap=0.0;
        for k in 0..self.source.angular_cells.len() {
            let local=self.ray(k,s.a)?;
            let moved=local.pullback(&g0,&g1)?;
            let ratio=moved.energy_ev/local.energy_ev;
            for i in 0..ne {
                let n=s.photons[k*ne+i];if n==0.0 {continue}
                let ev=self.energies[i]*ratio;
                let a=self.signature[i][0];
                if i==0 {first_node+=n;first_node_rate+=f*n*a;}
                if ev<self.energies[0] {
                    boundary+=f*n*a;bn+=n;continue;
                }
                assert!(ev<=*self.energies.last().unwrap());
                let hi=self.energies.partition_point(|&e|e<ev);
                let b=if hi==0 || self.energies[hi]==ev {self.signature[hi][0]} else {
                    let lo=hi-1;let w=(ev-self.energies[lo])/(self.energies[hi]-self.energies[lo]);
                    (1.0-w)*self.signature[lo][0]+w*self.signature[hi][0]
                };
                interior+=f*n*(a-b);sigma_remap+=f*n*b;
            }
        }
        let old_bn=s.ledgers.boundary_n;
        self.geometry_map(&mut s,to)?;
        let end=(1.0-s.gas.fractions[0])*self.c4ao_gamma(&s,self.n_h0_cm3/s.a.powi(3));
        let diff=s.ledgers.boundary_n-old_bn;
        Ok((s,[dt,before,end,boundary,interior,bn,diff,first_node,first_node_rate,sigma_remap,self.energies[0]]))
    }
}
