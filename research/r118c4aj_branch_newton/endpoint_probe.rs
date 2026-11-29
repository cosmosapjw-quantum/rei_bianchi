// Replay the bridge's last-step arithmetic on the two actual failed prefixes.
// No production driver or tolerance mutation.
fn main() {
    let a0=1.0_f64/21.0;
    let end=1.0_f64/(1.0+19.99990);
    for a in [4.76192460326318109e-2_f64] {
        let next=a0*((end/a0).ln()*8.0/8.0).exp();
        let mut du=(next/a).ln();
        let before=a*du.exp();
        if before>end {du=f64::from_bits(du.to_bits()-1);}
        let after=a*du.exp();
        let mut safe=end;
        let mut n=0;
        let safe_du=loop {
            let d=(safe/a).ln();
            if a*d.exp()<=end && a*d.exp()>a {break d;}
            safe=f64::from_bits(safe.to_bits()-1);n+=1;
            assert!(n<=16);
        };
        println!("end={end:.17e} before={before:.17e} after={after:.17e} overshoot_ulps={} safe={:.17e} target_ulps={n}",after.to_bits() as i64-end.to_bits() as i64,a*safe_du.exp());
        assert!(after>end && a*safe_du.exp()<=end);
    }
}
