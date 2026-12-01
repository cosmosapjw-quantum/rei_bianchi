//! QF-QK NP5 affine memory composition specialized to positive scalar photon
//! receivers. Frozen optical depth and constant injection over a subinterval.
use crate::Result;
#[derive(Clone, Copy, Debug)]
pub struct Moments {
    pub end: f64,
    pub mean: f64,
    pub first: f64,
    pub survival: f64,
    pub removed: f64,
    pub removed_first: f64,
    pub source_survival: f64,
    pub source_mean: f64,
}
pub fn coeff(t: f64) -> Result<[f64; 5]> {
    if !t.is_finite() || t < 0. {
        return Err("optical depth domain".into());
    }
    let e = (-t).exp();
    let (p, q, m, n) = if t < 0.1 {
        let (mut p, mut q, mut m, mut n) = (0., 0., 0., 0.);
        let mut v = 1.;
        for k in 0..20 {
            let kf = k as f64;
            p += v / (kf + 1.);
            m += v / (kf + 2.);
            q += v / ((kf + 1.) * (kf + 2.));
            n += v / ((kf + 1.) * (kf + 3.));
            v *= -t / (kf + 1.);
        }
        (p, q, m, n)
    } else {
        let p = -(-t).exp_m1() / t;
        let m = (p - e) / t;
        (p, (1. - p) / t, m, (0.5 - m) / t)
    };
    Ok([e, p, q, m, n])
}
pub fn advance(old: f64, source: f64, t: f64) -> Result<Moments> {
    if !old.is_finite() || !source.is_finite() || old < 0. || source < 0. {
        return Err("negative photon measure".into());
    }
    let [e, p, q, m, n] = coeff(t)?;
    let end = old * e + source * p;
    let mean = old * p + source * q;
    let first = old * m + source * n;
    let removed = t * mean;
    let removed_first = t * first;
    if !(end.is_finite()
        && mean.is_finite()
        && first >= 0.
        && first <= mean
        && removed.is_finite()
        && removed >= 0.)
        || (old + source - end - removed).abs() > 5e-13 * (old + source).max(1e-300)
    {
        return Err("finite affine photon invariant".into());
    }
    Ok(Moments {
        end,
        mean,
        first,
        survival: e,
        removed,
        removed_first,
        source_survival: p,
        source_mean: q,
    })
}
/// Exact elimination for frozen stage matrices of the scalar affine chain.
/// Retaining the homogeneous term is essential when the state is restarted.
#[derive(Clone, Copy, Debug)]
pub struct Affine {
    pub a: f64,
    pub b: f64,
}
impl Affine {
    pub fn identity() -> Self {
        Self { a: 1., b: 0. }
    }
    pub fn after(self, earlier: Self) -> Self {
        Self {
            a: self.a * earlier.a,
            b: self.a * earlier.b + self.b,
        }
    }
    pub fn apply(self, y: f64) -> f64 {
        self.a * y + self.b
    }
}
