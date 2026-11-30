
impl Driver {
    pub fn c4ap_ratio(&self,k:usize,from:f64,to:f64)->Result<f64,ForwardError>{
        let g0=self.background.point_at_scale(from)?.geometry()?;
        let g1=self.background.point_at_scale(to)?.geometry()?;
        let local=self.ray(k,from)?;
        let moved=local.pullback(&g0,&g1)?;
        Ok(moved.energy_ev/local.energy_ev)
    }
    pub fn c4ap_signature(&self,i:usize)->f64{self.signature[i][0]}
}
