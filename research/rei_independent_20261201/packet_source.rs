impl Driver{
 fn independent_projected_source(&self)->Result<AxbiSource,ForwardError>{
  let mut src=self.source.clone();let old=src.spectral_cells.clone();let mut cells=Vec::new();
  for c in &old{
    let e=c.energy_ev;let hi=self.energies.partition_point(|&v|v<e);
    if hi>=self.energies.len(){return Err(err("INDEPENDENT_SOURCE_SUPPORT"));}
    if hi==0||self.energies[hi]==e{
      cells.push(c.clone());
    }else{
      let l=self.energies[hi-1];let r=self.energies[hi];let w=(e-l)/(r-l);
      for (en,fr) in [(l,1.-w),(r,w)]{
       if fr>0.{let mut q=c.clone();q.energy_ev=en;q.photon_fraction*=fr;cells.push(q);}
      }
    }
  }
  let n=|s:&[crate::axbi_sources::SpectralCell]|s.iter().map(|x|x.photon_fraction).sum::<f64>();
  let u=|s:&[crate::axbi_sources::SpectralCell]|s.iter().map(|x|x.photon_fraction*x.energy_ev).sum::<f64>();
  assert!((n(&old)-n(&cells)).abs()<1e-13&& (u(&old)-u(&cells)).abs()<1e-12);
  src.spectral_cells=cells;Ok(src)
 }
}
