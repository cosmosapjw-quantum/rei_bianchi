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

/// Independent first-variation modes w=i-4u and h=3i+2u.
#[derive(Clone, Copy, Debug, Default)]
pub struct TangentModes {
    pub w: f64,
    pub h: f64,
}

fn phi(x: f64) -> f64 {
    if x == 0. {
        1.
    } else {
        -(-x).exp_m1() / x
    }
}

impl TangentModes {
    /// Exact with constant opacity and affine b in proper time (also exact
    /// with affine b in optical depth). In vacuum use the exact delta b.
    pub fn advance(&mut self, depth: f64, delta_b: f64) -> Result<()> {
        if !depth.is_finite() || depth < 0. || !delta_b.is_finite() {
            return Err("invalid tangent step".into());
        }
        let wd = 0.3 * depth;
        self.w = (-wd).exp() * self.w - 8. * delta_b * phi(wd);
        self.h = (-depth).exp() * self.h - 24. * delta_b * phi(depth);
        if !self.w.is_finite() || !self.h.is_finite() {
            return Err("nonfinite tangent modes".into());
        }
        Ok(())
    }

    pub fn i2(self) -> f64 {
        (self.w + 2. * self.h) / 7.
    }

    pub fn u(self) -> f64 {
        (self.h - 3. * self.w) / 14.
    }

    pub fn qspin2(self) -> f64 {
        (3_f64 / 8.).sqrt() * (8. / 15.) * self.u()
    }
}

/// Positive, finite-amplitude frozen collision exponential on invariant
/// directions. The full discrete rank-two gain is factorized G=UV, with V
/// the two ambient moments and U their direction-dependent projections.
/// R=VU is a 2x2 matrix. No continuum eigenvalues are imposed on R.
/// exp[d(G-I)] y = exp(-d) y + U f(R) V y,
/// f(x) = exp[(x-1)d] * (1-exp(-xd))/x.
/// Evaluate f(R) as f(lambda_lo) I + f[lambda_lo,lambda_hi](R-lambda_lo I).
/// Since R is entrywise positive, its real distinct eigenvalues bracket the
/// diagonal entries; the coefficient matrix in this representation is
/// nonnegative (f is increasing for d>=0). This retains all discrete angular
/// coordinates without an optically thick regime switch or loss of the
/// conserved-q free-streaming label.
fn frozen_rank_two(
    g: &[(f64, f64)],
    b: f64,
    y: &[[f64; 2]],
    d: f64,
) -> Result<(Vec<[f64; 2]>, f64, f64)> {
    if !d.is_finite() || d < 0. || !b.is_finite() {
        return Err("invalid frozen screen step".into());
    }
    if d == 0. {
        return Ok((
            y.to_vec(),
            0.,
            y.iter().flatten().copied().fold(f64::INFINITY, f64::min),
        ));
    }

    let mut r00 = 0.;
    let mut r01 = 0.;
    let mut r11 = 0.;
    let mut a = 0.;
    let mut z = 0.;
    for (&(mu, w), v) in g.iter().zip(y) {
        let (r, m2) = angular(b, mu);
        let wr = 0.25 * w * r;
        let f = 1.5 / r.powi(4);
        a += wr * (m2 * v[0] + v[1]);
        z += 2. * wr * (1. - m2) * v[0];
        r00 += wr * f * (m2 * m2 + 1.);
        r01 += wr * f * m2 * (1. - m2);
        r11 += 2. * wr * f * (1. - m2).powi(2);
    }
    let r10 = 2. * r01;
    let gap = ((r00 - r11).powi(2) + 4. * r10 * r01).sqrt();
    let hi = 0.5 * (r00 + r11 + gap);
    let lo = (r00 * r11 - r01 * r10) / hi;
    if !(lo.is_finite() && lo > 0. && gap > 0. && hi > lo) {
        return Err("degenerate screen moment map".into());
    }
    let f = |x: f64| ((x - 1.) * d).exp() * (-(-x * d).exp_m1() / x);
    let fl = f(lo);
    let fh = f(hi);
    let dd = (fh - fl) / gap;
    let ca = fl * a + dd * ((r00 - lo) * a + r01 * z);
    let cz = fl * z + dd * (r10 * a + (r11 - lo) * z);
    let e = (-d).exp();
    let mut min_val = f64::INFINITY;
    let mut next = Vec::with_capacity(y.len());
    for (&(mu, _), v) in g.iter().zip(y) {
        let (r, m2) = angular(b, mu);
        let f = 1.5 / r.powi(4);
        let p = [e * v[0] + f * (m2 * ca + (1. - m2) * cz), e * v[1] + f * ca];
        if p.iter().any(|v| !v.is_finite() || *v <= 0.) {
            return Err("screen PSD/nonfinite defect".into());
        }
        min_val = min_val.min(p[0]).min(p[1]);
        next.push(p);
    }
    let e0 = energy(g, b, y);
    let er = ((energy(g, b, &next) - e0) / e0).abs();
    // As for the native solver, measure rather than renormalize the discrete
    // collision energy. Retain its strict 1e-12 relative tolerance even for
    // stiff steps: report accumulated quadrature or arithmetic error.
    if !er.is_finite() || er > 1e-12 {
        return Err(format!(
            "screen collision energy defect {er:e} at depth {d:e}; refine angles"
        ));
    }
    Ok((next, er, min_val))
}

#[derive(Clone)]
struct PairState {
    y: Vec<[f64; 2]>,
    tangent: TangentModes,
}

/// Timing and geometry within a native history interval are interpolated
/// linearly in proper seconds. Opacity integral is therefore exact for this
/// interpolation; the history interpolation itself is a distinct error to be
/// checked by refining the input trajectory.
#[derive(Clone, Copy)]
struct ScreenInterval {
    dt: f64,
    k0: f64,
    k1: f64,
    b0: f64,
    b1: f64,
}

#[derive(Clone, Copy)]
struct StepAudit {
    energy: f64,
    minimum: f64,
}

#[derive(Default)]
struct PairAudit {
    max_energy: f64,
    min_eigen: f64,
    accepted_steps: usize,
    max_step_defect: f64,
}

impl ScreenInterval {
    fn step(
        &self,
        g: &[(f64, f64)],
        state: &PairState,
        l: f64,
        r: f64,
    ) -> Result<(PairState, StepAudit)> {
        let width = r - l;
        let mid = 0.5 * (l + r);
        let k = (1. - mid) * self.k0 + mid * self.k1;
        let b = (1. - mid) * self.b0 + mid * self.b1;
        let d = k * self.dt * width;
        let (y, er, minimum) = frozen_rank_two(g, b, &state.y, d)?;
        let mut tangent = state.tangent;
        tangent.advance(d, (self.b1 - self.b0) * width)?;
        Ok((
            PairState { y, tangent },
            StepAudit {
                energy: er,
                minimum,
            },
        ))
    }

    fn adaptive(
        &self,
        g: &[(f64, f64)],
        state: &PairState,
        l: f64,
        r: f64,
        atol: f64,
        level: usize,
        audit: &mut PairAudit,
    ) -> Result<PairState> {
        let (coarse, _) = self.step(g, state, l, r)?;
        let mid = 0.5 * (l + r);
        let (half, a1) = self.step(g, state, l, mid)?;
        let (fine, a2) = self.step(g, &half, mid, r)?;
        let mut defect = (coarse.tangent.w - fine.tangent.w)
            .abs()
            .max((coarse.tangent.h - fine.tangent.h).abs());
        let mut scale = fine.tangent.w.abs().max(fine.tangent.h.abs()).max(1.);
        for (a, b) in coarse.y.iter().flatten().zip(fine.y.iter().flatten()) {
            defect = defect.max((a - b).abs());
            scale = scale.max(b.abs());
        }
        // Per-native-interval local absolute budget apportioned by width;
        // floor is roundoff. Step doubling controls varying coefficients, not
        // missing information between native history knots. Use the positive
        // fine solution, never an extrapolated difference of the two.
        if defect <= (atol * (r - l)).max(64. * f64::EPSILON * scale) {
            audit.max_energy = audit.max_energy.max(a1.energy).max(a2.energy);
            audit.min_eigen = audit.min_eigen.min(a1.minimum).min(a2.minimum);
            audit.accepted_steps += 2;
            audit.max_step_defect = audit.max_step_defect.max(defect);
            return Ok(fine);
        }
        if level >= 30 || mid == l || mid == r {
            return Err(format!(
                "screen temporal control exhausted: defect {defect:e}"
            ));
        }
        let left = self.adaptive(g, state, l, mid, atol, level + 1, audit)?;
        self.adaptive(g, &left, mid, r, atol, level + 1, audit)
    }
}

/// Paired full and first-variation evolution with entirely independent states.
/// This is a screen experiment on prescribed opacity and proper-time history:
/// shear_factor scales the native b path (relative to its initial value), NOT
/// the native model or electron history, and is not a new coupled trajectory.
/// Every native interval is evolved. output_stride controls CSV thinning only;
/// substeps is the minimum number of temporal divisions per native interval.
#[derive(Clone, Copy, Debug)]
pub struct PairedOptions {
    pub nmu: usize,
    pub output_stride: usize,
    pub shear_factor: f64,
    pub substeps: usize,
    /// Local absolute step-doubling tolerance per native interval.
    pub atol: f64,
}

pub fn paired(m: &Model, h: &[Hist], opts: PairedOptions, mut out: impl Write) -> Result<()> {
    if h.len() < 2
        || opts.nmu < 4
        || opts.output_stride == 0
        || opts.substeps == 0
        || !opts.shear_factor.is_finite()
        || !opts.atol.is_finite()
        || opts.atol <= 0.
    {
        return Err("invalid paired screen options/history".into());
    }
    let g = gauss(opts.nmu);
    let mut state = PairState {
        y: vec![[1., 1.]; opts.nmu],
        tangent: TangentModes::default(),
    };
    let mut audit = PairAudit {
        min_eigen: 1.,
        ..PairAudit::default()
    };
    let b_start = h[0].p.b;
    let b_value = |x: Hist| opts.shear_factor * (x.p.b - b_start);
    let mut tau = 0.;
    writeln!(out,"a,t,tau,b,I0,I2,I4,Q0,Qspin2,tangentI2,tangentQspin2,tangentU,w,h,maxCollisionEnergyRel,minEigen,acceptedSteps,maxStepDefect")
        .map_err(|e| e.to_string())?;
    let mut emit = |x: Hist, tau: f64, state: &PairState, audit: &PairAudit| -> Result<()> {
        let b = b_value(x);
        let p = multipoles(&g, b, &state.y);
        let q = state.tangent;
        let row = [
            x.p.a,
            x.p.t,
            tau,
            b,
            p[0],
            p[1],
            p[2],
            p[3],
            p[4],
            q.i2(),
            q.qspin2(),
            q.u(),
            q.w,
            q.h,
            audit.max_energy,
            audit.min_eigen,
            audit.accepted_steps as f64,
            audit.max_step_defect,
        ];
        if row.iter().any(|v| !v.is_finite()) {
            return Err("nonfinite paired screen receiver".into());
        }
        writeln!(
            out,
            "{}",
            row.iter()
                .map(|x| format!("{x:.17e}"))
                .collect::<Vec<_>>()
                .join(",")
        )
        .map_err(|e| e.to_string())
    };
    emit(h[0], tau, &state, &audit)?;
    for (k, points) in h.windows(2).enumerate() {
        let a = points[0];
        let b = points[1];
        let interval = ScreenInterval {
            dt: b.p.t - a.p.t,
            k0: kap(m, a),
            k1: kap(m, b),
            b0: b_value(a),
            b1: b_value(b),
        };
        if !(interval.dt.is_finite()
            && interval.dt > 0.
            && interval.k0.is_finite()
            && interval.k0 >= 0.
            && interval.k1.is_finite()
            && interval.k1 >= 0.
            && b.p.a > a.p.a
            && interval.b0.is_finite()
            && interval.b1.is_finite())
        {
            return Err(format!("invalid paired screen history interval {k}"));
        }
        for j in 0..opts.substeps {
            let l = j as f64 / opts.substeps as f64;
            let r = (j + 1) as f64 / opts.substeps as f64;
            state = interval.adaptive(&g, &state, l, r, opts.atol, 0, &mut audit)?;
        }
        tau += interval.dt * 0.5 * (interval.k0 + interval.k1);
        if (k + 1) % opts.output_stride == 0 || k + 2 == h.len() {
            emit(b, tau, &state, &audit)?;
        }
    }
    Ok(())
}

#[cfg(test)]
mod paired_tests {
    use super::*;

    fn state(n: usize) -> PairState {
        PairState {
            y: vec![[1., 1.]; n],
            tangent: TangentModes::default(),
        }
    }

    #[test]
    fn tangent_vacuum_and_sign_normalization() {
        let mut t = TangentModes::default();
        t.advance(0., 0.125).unwrap();
        assert_eq!(t.i2(), -1.);
        assert_eq!(t.qspin2(), 0.);
        let mut t = TangentModes::default();
        t.advance(2., 0.1).unwrap();
        // Frozen proper-time linear forcing, evaluated from the independent
        // scalar solutions and reconstructed in the physical-angle basis.
        let w = -8. * 0.1 * (1. - (-0.6_f64).exp()) / 0.6;
        let h = -24. * 0.1 * (1. - (-2_f64).exp()) / 2.;
        assert!((t.i2() - (w + 2. * h) / 7.).abs() < 1e-15);
        assert!((t.qspin2() - (3_f64 / 8.).sqrt() * 8. / 15. * (h - 3. * w) / 14.).abs() < 1e-15);
        assert!(t.qspin2() > 0.);
    }

    #[test]
    fn full_vacuum_finite_amplitude_and_linear_sign() {
        let g = gauss(32);
        let initial = state(32);
        let (end, er, _) = frozen_rank_two(&g, 0.2, &initial.y, 0.).unwrap();
        assert_eq!(end, initial.y);
        assert_eq!(er, 0.);
        let b = 1e-5;
        let pos = multipoles(&g, b, &end);
        let neg = multipoles(&g, -b, &end);
        assert!(((pos[1] - neg[1]) / (2. * b) + 8.).abs() < 1e-7);
        assert_eq!(pos[4], 0.);
        assert_eq!(neg[4], 0.);
        assert!(multipoles(&g, 0.2, &end)[2].abs() > 0.1);
    }

    #[test]
    fn full_frozen_slab_exact_and_stiff() {
        let g = gauss(32);
        // At b=0, polarize a physical-angle perturbation explicitly.
        let i = -0.08;
        let u = 0.0002;
        let y: Vec<_> = g
            .iter()
            .map(|&(mu, _)| {
                let ii = 1. + i * p2(mu * mu);
                let q = u * (1. - mu * mu);
                [ii + q, ii - q]
            })
            .collect();
        let (end, _, _) = frozen_rank_two(&g, 0., &y, 3.).unwrap();
        let p = multipoles(&g, 0., &end);
        let w = (i - 4. * u) * (-0.9_f64).exp();
        let h = (3. * i + 2. * u) * (-3_f64).exp();
        assert!((p[1] - (w + 2. * h) / 7.).abs() < 1e-13);
        assert!((p[4] - (3_f64 / 8.).sqrt() * 8. / 15. * (h - 3. * w) / 14.).abs() < 1e-13);
        // A nonzero frozen geometry retains direction-dependent gain.
        // Thick scattering equilibrates physical B_theta=B_phi=I0,
        // rather than uniform invariant-label y.
        let b = 0.08;
        let (end, er, min) = frozen_rank_two(&g, b, &y, 1000.).unwrap();
        let e0 = energy(&g, b, &y);
        let p = multipoles(&g, b, &end);
        assert!(er < 1e-11 && min > 0.);
        assert!((p[0] - e0).abs() < 1e-11);
        assert!(p[1..].iter().all(|v| v.abs() < 1e-11));
        for (&(mu, _), y) in g.iter().zip(&end) {
            let r4 = angular(b, mu).0.powi(4);
            assert!((r4 * y[0] - e0).abs() < 1e-11);
            assert!((r4 * y[1] - e0).abs() < 1e-11);
        }
        let (half, _, _) = frozen_rank_two(&g, b, &y, 500.).unwrap();
        let (two, _, _) = frozen_rank_two(&g, b, &half, 500.).unwrap();
        assert!(two
            .iter()
            .flatten()
            .zip(end.iter().flatten())
            .all(|(a, b)| (a - b).abs() < 1e-11));
    }

    #[test]
    fn rank_two_matches_native_gain_powers_at_finite_b() {
        let g = gauss(32);
        let b = -0.08;
        let d = 0.04;
        let y: Vec<_> = g
            .iter()
            .map(|&(mu, _)| [1. + 0.2 * p2(mu * mu), 1. - 0.1 * p4(mu * mu)])
            .collect();
        let (end, _, _) = frozen_rank_two(&g, b, &y, d).unwrap();
        let mut v = y.clone();
        let mut z = y;
        for k in 1..=12 {
            v = gain(&g, b, &v);
            for (r, q) in z.iter_mut().zip(&mut v) {
                for l in 0..2 {
                    q[l] *= d / k as f64;
                    r[l] += q[l];
                }
            }
        }
        let decay = (-d).exp();
        assert!(end
            .iter()
            .flatten()
            .zip(z.iter().flatten())
            .all(|(x, y)| (*x - decay * *y).abs() < 2e-15));
    }

    #[test]
    fn paired_nonconstant_history_adapts() {
        let g = gauss(32);
        let interval = ScreenInterval {
            dt: 1.,
            k0: 0.1,
            k1: 2.,
            b0: 0.,
            b1: 0.01,
        };
        let mut a = PairAudit {
            min_eigen: 1.,
            ..PairAudit::default()
        };
        let mut b = PairAudit {
            min_eigen: 1.,
            ..PairAudit::default()
        };
        let loose = interval
            .adaptive(&g, &state(32), 0., 1., 1e-6, 0, &mut a)
            .unwrap();
        let tight = interval
            .adaptive(&g, &state(32), 0., 1., 1e-9, 0, &mut b)
            .unwrap();
        assert!(b.accepted_steps > a.accepted_steps && a.accepted_steps > 2);
        assert!((loose.tangent.i2() - tight.tangent.i2()).abs() < 1e-6);
        assert!(tight
            .y
            .iter()
            .flatten()
            .zip(loose.y.iter().flatten())
            .all(|(a, b)| (a - b).abs() < 1e-6));
        assert!(b.min_eigen > 0.);
    }
}
