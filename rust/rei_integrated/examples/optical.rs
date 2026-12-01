use rei_integrated::{
    diagnostics::gauss,
    transport::{Case, Model, A0, A1, C},
    Result,
};
fn main() -> Result<()> {
    let a: Vec<_> = std::env::args().collect();
    let q = match a[1].as_str() {
        "ZERO" => 0.,
        "PLUS" | "SAMEH" => 0.01,
        "HALF" => 0.005,
        _ => return Err("case".into()),
    };
    let m = Model::new(
        Case {
            shear: q,
            same_h: a[1] == "SAMEH",
        },
        32,
        8,
        32,
    )?;
    let data = std::fs::read_to_string(&a[2]).map_err(|e| e.to_string())?;
    let h: Vec<Vec<f64>> = data
        .lines()
        .skip(1)
        .map(|l| l.split(',').map(|v| v.parse().unwrap()).collect())
        .collect();
    let p = m.initial()?;
    let o = m.next(p, A1)?;
    let sigma = 6.6524587321e-25;
    let g = |v: &[f64]| C * sigma * m.nh0 * v[2] / v[0].powi(3);
    let mut tau = vec![0.; h.len()];
    for i in 1..h.len() {
        tau[i] = tau[i - 1] + 0.5 * (g(&h[i - 1]) + g(&h[i])) * (h[i][1] - h[i - 1][1]);
    }
    let interp = |aa: f64| {
        let j = h.partition_point(|v| v[0] < aa).clamp(1, h.len() - 1);
        let f = (aa - h[j - 1][0]) / (h[j][0] - h[j - 1][0]);
        let x = m.next(p, aa).unwrap();
        let dt = x.t - h[j - 1][1];
        let xe = h[j - 1][2] + f * (h[j][2] - h[j - 1][2]);
        let rate = C * sigma * m.nh0 * xe / aa.powi(3);
        let v = tau[j - 1] + 0.5 * (g(&h[j - 1]) + rate) * dt;
        let st = h[j - 1][3] + f * (h[j][3] - h[j - 1][3]);
        (tau[h.len() - 1] - v, h[h.len() - 1][3] - st, xe, x)
    };
    println!("z,quad_n,monopole,quadrupole,hexadecapole,fixed_time_tau,linear_quad,max_root,max_ledger_difference");
    for z in [0.1, 0.5, 1., 2., 3.] {
        let aa = A1 / (1. + z);
        let (t0, _, xe, e) = interp(aa);
        let lin = 2. * C * sigma * m.nh0 * xe / aa.powi(3) / e.h * (e.b - o.b);
        for n in [16, 32, 64] {
            let (mut a0, mut a2, mut a4, mut root, mut err) = (0., 0., 0., 0_f64, 0_f64);
            for (mu, w) in gauss(n) {
                let red = |a: f64| {
                    let d = m.next(p, a).unwrap().b - o.b;
                    A1 / a * ((2. * d).exp() * (1. - mu * mu) + (-4. * d).exp() * mu * mu).sqrt()
                };
                let (mut lo, mut hi) = (A0, A1);
                if red(lo) < 1. + z {
                    return Err("redshift outside history".into());
                }
                for _ in 0..50 {
                    let a = 0.5 * (lo + hi);
                    if red(a) > 1. + z {
                        lo = a
                    } else {
                        hi = a
                    }
                }
                let a = 0.5 * (lo + hi);
                root = root.max((red(a) - 1. - z).abs());
                let (t, st, _, _) = interp(a);
                err = err.max((t - st).abs());
                a0 += 0.5 * w * t;
                a2 += 2.5 * w * t * (3. * mu * mu - 1.) / 2.;
                a4 += 4.5 * w * t * (35. * mu.powi(4) - 30. * mu * mu + 3.) / 8.;
            }
            println!(
                "{z},{n},{a0:.17e},{a2:.17e},{a4:.17e},{t0:.17e},{lin:.17e},{root:.17e},{err:.17e}"
            );
        }
    }
    Ok(())
}
