//! RKTE cold Thomson screen gain, axisymmetric specialization on a
//! prescribed LRS Bianchi I metric. No spatial perturbations or Einstein
//! feedback. Initial brightness isotropic and unpolarized at A0.
use crate::{atomic_feedback::Hist, diagnostics::gauss, sum, transport::*, Result};
use std::io::Write;
const SIGMA_T: f64 = 6.6524587321e-25;
fn xe(h: Hist) -> f64 {
    h.x[0] + FHE * (h.x[1] + 2. * h.x[2])
}
fn kap(m: &Model, h: Hist) -> f64 {
    C * SIGMA_T * m.nh0 / h.p.a.powi(3) * xe(h)
}
fn angular(b: f64, mu: f64) -> (f64, f64) {
    let ap = (2. * b).exp() * (1. - mu * mu);
    let az = (-4. * b).exp() * mu * mu;
    ((ap + az).sqrt(), az / (ap + az))
}
fn p2(mu2: f64) -> f64 {
    (3. * mu2 - 1.) / 2.
}
fn p4(mu2: f64) -> f64 {
    (35. * mu2 * mu2 - 30. * mu2 + 3.) / 8.
}
fn pol_basis(mu2: f64) -> f64 {
    (3_f64 / 8.).sqrt() * (1. - mu2)
}
/// y uses conserved-q energy integration; physical compensated brightness
/// is r^4 y and angular measure is r^-3 dmu0. The RKTE tensor gain
/// (3/2) P <J> P becomes a rank-two positive gain in this symmetry.
fn gain(g: &[(f64, f64)], b: f64, y: &[[f64; 2]]) -> Vec<[f64; 2]> {
    let mut a = 0.;
    let mut z = 0.;
    for (&(mu, w), v) in g.iter().zip(y) {
        let (r, m2) = angular(b, mu);
        a += 0.25 * w * r * (m2 * v[0] + v[1]);
        z += 0.5 * w * r * (1. - m2) * v[0];
    }
    g.iter()
        .map(|&(mu, _)| {
            let (r, m2) = angular(b, mu);
            let f = 1.5 / r.powi(4);
            [f * (m2 * a + (1. - m2) * z), f * a]
        })
        .collect()
}
fn energy(g: &[(f64, f64)], b: f64, y: &[[f64; 2]]) -> f64 {
    sum(g
        .iter()
        .zip(y)
        .map(|(&(mu, w), v)| 0.25 * w * angular(b, mu).0 * (v[0] + v[1])))
}
fn multipoles(g: &[(f64, f64)], b: f64, y: &[[f64; 2]]) -> [f64; 5] {
    let mut x = [0.; 5];
    for (&(mu, w), v) in g.iter().zip(y) {
        let (r, m2) = angular(b, mu);
        let i = 0.25 * w * r * (v[0] + v[1]);
        let q = 0.25 * w * r * (v[0] - v[1]);
        x[0] += i;
        x[1] += 5. * i * p2(m2);
        x[2] += 9. * i * p4(m2);
        x[3] += q;
        x[4] += q * pol_basis(m2);
    }
    x
}
/// Positive frozen collision exponential, with tail verified by term size.
/// Geometry is midpoint frozen only in the collision operator; free streaming
/// uses the exact conserved-q label and physical screen measure.
pub fn polarized(
    m: &Model,
    h: &[Hist],
    nmu: usize,
    stride: usize,
    mut out: impl Write,
) -> Result<()> {
    let g = gauss(nmu);
    let mut y = vec![[1., 1.]; nmu];
    let mut thin = vec![[1., 1.]; nmu];
    let mut tau = 0.;
    let mut max_energy = 0_f64;
    let mut max_tail = 0_f64;
    let mut min_val = 1_f64;
    writeln!(
        out,
        "a,tau,b,I0,I2,I4,Q0,Qspin2,freeI2,thinQspin2,maxCollisionEnergyRel,maxTail,minEigen"
    )
    .map_err(|e| e.to_string())?;
    let mut i = 0;
    while i + 1 < h.len() {
        let j = (i + stride).min(h.len() - 1);
        let a = h[i];
        let b = h[j];
        let mid = m.next(a.p, (a.p.a * b.p.a).sqrt())?;
        let d = 0.5 * (kap(m, a) + kap(m, b)) * (b.p.t - a.p.t);
        if !(0. <= d && d < 0.1) {
            return Err("polarized optical step".into());
        }
        let e0 = energy(&g, mid.b, &y);
        let mut v = y.clone();
        let mut z = y.clone();
        for k in 1..=12 {
            v = gain(&g, mid.b, &v);
            for q in &mut v {
                for p in q {
                    *p *= d / k as f64;
                }
            }
            for (z, v) in z.iter_mut().zip(&v) {
                z[0] += v[0];
                z[1] += v[1];
            }
        }
        let tail = v.iter().flat_map(|x| x.iter()).copied().fold(0., f64::max);
        max_tail = max_tail.max(tail);
        if tail > 1e-16 {
            return Err("polarized exponential tail".into());
        }
        let e = (-d).exp();
        for z in &mut z {
            z[0] *= e;
            z[1] *= e;
            min_val = min_val.min(z[0]).min(z[1]);
        }
        let er = (energy(&g, mid.b, &z) - e0).abs() / e0.abs().max(1e-300);
        max_energy = max_energy.max(er);
        if min_val <= 0. || er > 1e-12 {
            return Err(format!("screen PSD/energy defect {er:e}"));
        }
        // Single-scattering control: use collisionless radiation as gain
        // source throughout, retain exact survival against subsequent loss.
        let src = gain(&g, mid.b, &vec![[1., 1.]; nmu]);
        let q = -(-d).exp_m1();
        for (v, s) in thin.iter_mut().zip(src) {
            for k in 0..2 {
                v[k] = e * v[k] + q * s[k];
            }
        }
        y = z;
        tau += d;
        let p = multipoles(&g, b.p.b, &y);
        let c = multipoles(&g, b.p.b, &vec![[1., 1.]; nmu]);
        let th = multipoles(&g, b.p.b, &thin);
        let v = [
            b.p.a, tau, b.p.b, p[0], p[1], p[2], p[3], p[4], c[1], th[4], max_energy, max_tail,
            min_val,
        ];
        writeln!(
            out,
            "{}",
            v.iter()
                .map(|x| format!("{x:.17e}"))
                .collect::<Vec<_>>()
                .join(",")
        )
        .map_err(|e| e.to_string())?;
        i = j;
    }
    Ok(())
}
fn red(p: Point, obs: Point, mu: f64) -> f64 {
    obs.a / p.a * angular(p.b - obs.b, mu).0 - 1.
}
/// Fixed observed redshift: directional emission endpoint, Jacobian of
/// redshift along the exact characteristic, no angular average of tau
/// substituted for the directional visibility.
pub fn visibility(m: &Model, h: &[Hist], nmu: usize, mut out: impl Write) -> Result<()> {
    let g = gauss(nmu);
    let obs = h.last().unwrap().p;
    let mut tau = vec![0.; h.len()];
    for j in (0..h.len() - 1).rev() {
        tau[j] = tau[j + 1] + 0.5 * (kap(m, h[j]) + kap(m, h[j + 1])) * (h[j + 1].p.t - h[j].p.t);
    }
    let mut normerr = 0_f64;
    let mut minjac = f64::INFINITY;
    for &(mu, _) in &g {
        let mut integral = 0.;
        let v = |j: usize| {
            let p = h[j].p;
            let z = red(p, obs, mu);
            let (_, m2) = angular(p.b - obs.b, mu);
            let jac = (1. + z) * (p.h + p.s * (3. * m2 - 1.));
            (z, kap(m, h[j]) * (-tau[j]).exp() / jac, jac)
        };
        for j in 1..h.len() {
            let (a, fa, ja) = v(j - 1);
            let (b, fb, jb) = v(j);
            if a <= b || ja <= 0. || jb <= 0. {
                return Err("nonmonotone visibility".into());
            }
            minjac = minjac.min(ja).min(jb);
            integral += 0.5 * (a - b) * (fa + fb);
        }
        normerr = normerr.max((integral - (-(-tau[0]).exp_m1())).abs());
    }
    writeln!(out,"z,mean_g,g2,g4,mean_tau,tau2,tau4,mean_a,a2,normalization_abs,root_defect,minJac,tau_total").map_err(|e|e.to_string())?;
    for z in [0.1, 0.5, 1., 1.5, 2., 2.5, 3.] {
        let mut v = [0.; 8];
        let mut rerr = 0_f64;
        for &(mu, w) in &g {
            let k = h.partition_point(|p| red(p.p, obs, mu) > z);
            if k == 0 || k == h.len() {
                return Err("observed redshift support".into());
            }
            let mut l = h[k - 1].p.a;
            let mut r = h[k].p.a;
            let p0 = h[k - 1].p;
            for _ in 0..48 {
                let a = 0.5 * (l + r);
                if a == l || a == r {
                    break;
                }
                let p = m.next(p0, a)?;
                if red(p, obs, mu) > z {
                    l = a
                } else {
                    r = a
                }
            }
            let a = 0.5 * (l + r);
            let p = m.next(p0, a)?;
            rerr = rerr.max((red(p, obs, mu) - z).abs());
            let u = (a - h[k - 1].p.a) / (h[k].p.a - h[k - 1].p.a);
            let x = xe(h[k - 1]) * (1. - u) + xe(h[k]) * u;
            let t = tau[k - 1] * (1. - u) + tau[k] * u;
            let (_, m2) = angular(p.b - obs.b, mu);
            let jac = (1. + z) * (p.h + p.s * (3. * m2 - 1.));
            let vis = C * SIGMA_T * m.nh0 / a.powi(3) * x * (-t).exp() / jac;
            let w = w * 0.5;
            v[0] += w * vis;
            v[1] += 5. * w * vis * p2(mu * mu);
            v[2] += 9. * w * vis * p4(mu * mu);
            v[3] += w * t;
            v[4] += 5. * w * t * p2(mu * mu);
            v[5] += 9. * w * t * p4(mu * mu);
            v[6] += w * a;
            v[7] += 5. * w * a * p2(mu * mu);
        }
        let a = [
            z, v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], normerr, rerr, minjac, tau[0],
        ];
        writeln!(
            out,
            "{}",
            a.iter()
                .map(|x| format!("{x:.17e}"))
                .collect::<Vec<_>>()
                .join(",")
        )
        .map_err(|e| e.to_string())?;
    }
    Ok(())
}
