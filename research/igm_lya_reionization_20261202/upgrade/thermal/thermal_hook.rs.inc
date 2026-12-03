// One accepted midpoint step, including exact pre/post adiabatic substeps.
// Signed kinetic heating per hydrogen nucleus, and additive temperature terms.
{
    let midpoint = gas(std::array::from_fn(|i| (x0[i]+x[i])*0.5))?;
    let [h2,he2,he3] = midpoint.fractions;
    let absorbers = [1.-h2, FHE*(1.-he2-he3), FHE*he2];
    let eta = |g:IgmGasState| 1.+FHE+g.fractions[0]+FHE*(g.fractions[1]+2.*g.fractions[2]);
    let factor = 2./(3.*c.kb_erg_k);
    let kelvin_per_erg = factor*(1./eta(pre)+1./eta(chem))*0.5;
    let particle_k = factor*(pre.w_erg_per_h+chem.w_erg_per_h)*0.5*(1./eta(chem)-1./eta(pre));
    let adiabatic_k = factor*((pre.w_erg_per_h-old.gas.w_erg_per_h)/eta(pre)+(g.w_erg_per_h-chem.w_erg_per_h)/eta(chem));
    let d_w = |rate:f64| rate*dt/nh;
    let mut micro = Vec::with_capacity(16);
    for i in 0..3 { micro.push(dt*absorbers[i]*r.heat[i]); }
    for v in [p.ci_thermal_sink_erg_cm3_s,p.ce_thermal_sink_erg_cm3_s,p.rr_thermal_sink_erg_cm3_s] {
        for rate in v { micro.push(-d_w(rate)); }
    }
    micro.push(-d_w(p.dr_thermal_sink_erg_cm3_s));
    micro.push(-d_w(p.freefree_thermal_sink_erg_cm3_s));
    micro.push(d_w(p.cmb_to_gas_erg_cm3_s));
    let mut row=vec![end.a,end.t,dt,factor*g.w_erg_per_h/eta(g),particle_k,adiabatic_k];
    row.extend(micro.into_iter().map(|e|e*kelvin_per_erg));
    eprint!("THERM"); for val in row {eprint!(",{:.16e}",val);} eprintln!();
}
