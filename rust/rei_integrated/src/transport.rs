//! No repeated energy remap. E=q*D(a,mu), q labels the conserved initial
//! covariant photon momentum norm. Positive projected source preserves per
//! threshold-class N and U, independently of radiation node count. A
//! Hermite-in-proper-time characteristic is split at every threshold;
//! segment opacity/source frozen, segment energy linear for work integrals.
use crate::{
    cv,
    moments::{advance, Affine},
    sum, Result,
};
use rei_microphysics::igm_background::{FlatFlrwBackground, FlatFlrwConfig};
use rei_microphysics::igm_thermal::IgmPhotoInput;
use rei_microphysics::{
    axbi_background::{AxbiBackground, BackgroundFamily, Cosmology},
    axbi_sources::AxbiSource,
    Absorber, AtomicProvider, HHeModel,
};
pub const A0: f64 = 1. / 21.;
pub const A1: f64 = 0.2;
pub const T0: f64 = 8.098143045064857;
pub const FHE: f64 = 0.2454 / (4. * (1. - 0.2454));
pub const C: f64 = 2.99792458e10;
pub const EV: f64 = 1.602176634e-12;
pub const CUT: [f64; 4] = [13.6, 24.59, 54.42, 100.];
#[derive(Clone, Copy, Debug)]
pub struct Point {
    pub a: f64,
    pub t: f64,
    pub b: f64,
    pub h: f64,
    pub s: f64,
}
impl Point {
    pub fn ray(&self, mu: f64) -> (f64, f64, f64) {
        let ap = (2. * self.b).exp() * (1. - mu * mu);
        let az = (-4. * self.b).exp() * mu * mu;
        let r = (ap + az).sqrt();
        let d = A0 / self.a * r;
        let m2 = az / (ap + az);
        (d, -d * (self.h + self.s * (3. * m2 - 1.)), r.powi(-3))
    }
}
#[derive(Clone, Copy, Debug)]
pub struct Case {
    pub shear: f64,
    pub same_h: bool,
}
pub struct Model {
    pub bg: AxbiBackground,
    pub cosmology: Cosmology,
    pub case: Case,
    pub nh0: f64,
    pub source: AxbiSource,
    pub mu: Vec<f64>,
    pub angular_weight: Vec<f64>,
    pub q: Vec<f64>,
    pub dlog: f64,
    pub source_mom: [[f64; 2]; 3],
    pub source_mode: usize,
}
impl Model {
    pub fn new(case: Case, nq: usize, nmu: usize, ns: usize) -> Result<Self> {
        if !(32..=8192).contains(&nq) || case.shear.abs() > 0.05 {
            return Err("model resolution or monotone-shear domain".into());
        }
        let h0 = 67.4 * 1e5 / 3.0856775814913673e24;
        let cos = Cosmology {
            h0_per_s: h0,
            omega_m: 0.315,
            omega_r: 9.2e-5,
            omega_lambda: 1. - 0.315 - 9.2e-5,
        };
        let flat = cv(FlatFlrwBackground::new(FlatFlrwConfig {
            h0_per_s: h0,
            omega_m: cos.omega_m,
            omega_r: cos.omega_r,
            omega_lambda: cos.omega_lambda,
            omega_b: 0.0224 / 0.674_f64.powi(2),
            helium_mass_fraction: 0.2454,
            tcmb0_k: 2.7255,
            ln_a_min: A0.ln(),
            ln_a_max: A1.ln(),
            parameter_source: "AX01_SCENARIO_LOCK".into(),
        }))?;
        let nh0 = flat.n_h_comoving_cm3();
        let bg = cv(AxbiBackground::new(
            cos,
            A0,
            A1,
            0.,
            case.shear,
            if case.same_h {
                BackgroundFamily::SameHDiagnostic
            } else {
                BackgroundFamily::PhysicalDensityFixed
            },
            4096,
        ))?;
        let source = cv(AxbiSource::new(nh0, 0.2, ns, nmu))?;
        let mut mu = vec![];
        let mut angular_weight = vec![];
        for a in &source.angular_cells {
            if a.mu > 0. {
                mu.push(a.mu);
                angular_weight.push(2. * a.count_fraction);
            }
        }
        if (sum(angular_weight.iter().copied()) - 1.).abs() > 1e-13 {
            return Err("even angular quadrature".into());
        }
        let dlog = (460. / CUT[0]).ln() / nq as f64;
        let q = (0..nq)
            .map(|i| CUT[0] * (dlog * (i as f64 + 0.5)).exp())
            .collect();
        let mut source_mom = [[0.; 2]; 3];
        for cell in &source.spectral_cells {
            let k = class(cell.energy_ev);
            source_mom[k][0] += cell.photon_fraction;
            source_mom[k][1] += cell.photon_fraction * cell.energy_ev;
        }
        Ok(Self {
            bg,
            cosmology: cos,
            case,
            nh0,
            source,
            mu,
            angular_weight,
            q,
            dlog,
            source_mom,
            source_mode: 1,
        })
    }
    pub fn size(&self) -> usize {
        self.mu.len() * self.q.len()
    }
    pub fn rates(&self, a: f64) -> Result<(f64, f64)> {
        let hf = cv(self.cosmology.hubble_flrw(a))?;
        let s = self.case.shear * cv(self.cosmology.hubble_flrw(A0))? * (A0 / a).powi(3);
        Ok((if self.case.same_h { hf } else { hf.hypot(s) }, s))
    }
    pub fn initial(&self) -> Result<Point> {
        let (h, s) = self.rates(A0)?;
        Ok(Point {
            a: A0,
            t: 0.,
            b: 0.,
            h,
            s,
        })
    }
    pub fn next(&self, p: Point, a: f64) -> Result<Point> {
        let x = cv(self.bg.interval_increment(p.a, a))?;
        let (h, s) = self.rates(a)?;
        Ok(Point {
            a,
            t: p.t + x.proper_time_s,
            b: p.b + x.delta_b,
            h,
            s,
        })
    }
    pub fn inventory(&self, p: Point, n: &[f64]) -> [f64; 2] {
        [
            sum(n.iter().copied()),
            sum(n
                .chunks_exact(self.q.len())
                .zip(&self.mu)
                .flat_map(|(row, mu)| {
                    let d = p.ray(*mu).0;
                    row.iter().zip(&self.q).map(move |(n, q)| n * q * d)
                })),
        ]
    }
    pub fn gamma(&self, p: Point, n: &[f64]) -> Result<[f64; 3]> {
        let a = AtomicProvider::reference();
        let mut g = [0.; 3];
        let nh = self.nh0 / p.a.powi(3);
        for (r, mu) in self.mu.iter().enumerate() {
            let d = p.ray(*mu).0;
            for (i, q) in self.q.iter().enumerate() {
                let v = n[r * self.q.len() + i];
                if v == 0. {
                    continue;
                }
                let e = q * d;
                for k in 0..3 {
                    g[k] += C * nh * v * cv(a.cross_section(spec(k), e))?;
                }
            }
        }
        Ok(g)
    }
}
pub(crate) fn class(e: f64) -> usize {
    if e < CUT[1] {
        0
    } else if e < CUT[2] {
        1
    } else {
        2
    }
}
pub(crate) fn spec(k: usize) -> Absorber {
    [Absorber::HI, Absorber::HeI, Absorber::HeII][k]
}
fn hermite(a: f64, b: f64, da: f64, db: f64, x: f64) -> f64 {
    let s = x * x * (3. - 2. * x);
    a + (b - a) * s + x * (1. - x) * ((1. - x) * da - x * db)
}
fn crossing<F: Fn(f64) -> f64>(f: &F, c: f64) -> f64 {
    let (mut l, mut h) = (0., 1.);
    for _ in 0..48 {
        let m = (l + h) * 0.5;
        if f(m) > c {
            l = m
        } else {
            h = m
        }
    }
    (l + h) * 0.5
}
#[derive(Clone, Debug)]
pub struct Segment {
    pub e0: f64,
    pub e1: f64,
    pub opacity: [f64; 3],
    pub source: f64,
    weight: f64,
    duration: f64,
}
impl Segment {
    fn energy(&self) -> f64 {
        0.5 * (self.e0 + self.e1)
    }
}
#[derive(Clone, Copy, Debug)]
pub struct Node {
    pub first: usize,
    pub last: usize,
    pub boundary: bool,
}
#[derive(Clone, Debug)]
pub struct Slab {
    pub nodes: Vec<Node>,
    pub segments: Vec<Segment>,
    pub source_n: f64,
    pub source_u: f64,
    pub crossings: usize,
    pub source_moment_error: f64,
    pub max_tilt: f64,
}
/// Positive exponential moment projection: fixes count and first energy moment
/// within each opacity class, not a claim to preserve all receiver moments.
fn project(s: &mut [Segment], ids: &[usize], n: f64, u: f64) -> Result<(f64, f64)> {
    if n == 0. {
        return Ok((0., 0.));
    }
    if ids.is_empty() {
        return Err("source class empty".into());
    }
    let mean = u / n;
    let lo = ids
        .iter()
        .map(|&i| s[i].energy())
        .fold(f64::INFINITY, f64::min);
    let hi = ids
        .iter()
        .map(|&i| s[i].energy())
        .fold(f64::NEG_INFINITY, f64::max);
    if !(lo < mean && mean < hi) {
        return Err(format!(
            "source class mean outside convex hull: {lo} {mean} {hi}"
        ));
    }
    let mut l = 0.;
    let mut done = false;
    let mut z = 0.;
    for _ in 0..20 {
        let (mut w0, mut w1, mut w2) = (0., 0., 0.);
        for &i in ids {
            let d = s[i].energy() / mean - 1.;
            let w = s[i].weight * (l * d).exp();
            w0 += w;
            w1 += w * d;
            w2 += w * d * d;
        }
        if !w0.is_finite() || w0 <= 0. {
            return Err("source moment tilt overflow".into());
        }
        z = w0;
        let m = w1 / w0;
        if m.abs() < 2e-14 {
            done = true;
            break;
        }
        let var = w2 / w0 - m * m;
        if var <= 0. {
            return Err("source moment tilt singular".into());
        }
        l -= (m / var).clamp(-8., 8.);
    }
    if !done {
        return Err("source moment tilt nonconvergence".into());
    }
    for &i in ids {
        s[i].source = n * s[i].weight * (l * (s[i].energy() / mean - 1.)).exp() / z;
    }
    let dn = (sum(ids.iter().map(|&i| s[i].source)) / n - 1.).abs();
    let du = (sum(ids.iter().map(|&i| s[i].source * s[i].energy())) / u - 1.).abs();
    let er = dn.max(du);
    if er > 1e-12 {
        return Err("source moments".into());
    }
    Ok((er, l.abs()))
}
// Three-point GL integrates smooth source hats; each interval has
// separate number and energy moments, with no interpolation across a threshold.
fn hat_weights(
    s: &mut [Segment],
    ids: &mut [usize],
    lo: f64,
    hi: f64,
    kt: f64,
    mode: usize,
) -> Result<()> {
    if ids.len() < 2 {
        return Err("insufficient source class nodes".into());
    }
    ids.sort_by(|&i, &j| s[i].energy().total_cmp(&s[j].energy()));
    for &i in ids.iter() {
        s[i].weight = 0.;
    }
    let g = |e: f64| e * e / (e / kt).exp_m1();
    let quad = |a: f64, b: f64| -> [f64; 2] {
        let m = 0.5 * (a + b);
        let h = 0.5 * (b - a);
        let mut v = [0.; 2];
        for (q, w) in [
            (-0.7745966692414834, 5. / 9.),
            (0., 8. / 9.),
            (0.7745966692414834, 5. / 9.),
        ] {
            let e = m + h * q;
            let n = h * w * g(e);
            v[0] += n;
            v[1] += n * e;
        }
        v
    };
    let a = ids[0];
    let b = *ids.last().unwrap();
    s[a].weight += quad(lo, s[a].energy())[0];
    s[b].weight += quad(s[b].energy(), hi)[0];
    for pair in ids.windows(2) {
        let (i, j) = (pair[0], pair[1]);
        let (l, r) = (s[i].energy(), s[j].energy());
        if r <= l {
            return Err("duplicate source quadrature energy".into());
        }
        let [n, u] = quad(l, r);
        let v = (u - l * n) / (r - l);
        if !(0. <= v && v <= n) {
            return Err("source hat moment infeasible".into());
        }
        s[i].weight += n - v;
        s[j].weight += v;
    }
    for (j, &i) in ids.iter().enumerate() {
        let mut w = s[i].duration;
        if mode == 2 {
            // Smooth receiver ownership at the class boundaries. Positive ramp over
            // one local node spacing, with exact moment correction after taper.
            if j == 0 {
                w *= ((s[i].energy() - lo) / (s[ids[1]].energy() - s[i].energy())).min(1.);
            }
            if j + 1 == ids.len() {
                w *= ((hi - s[i].energy()) / (s[i].energy() - s[ids[j - 1]].energy())).min(1.);
            }
        }
        s[i].weight *= w;
    }
    Ok(())
}
impl Slab {
    pub fn new(m: &Model, p0: Point, p1: Point, pm: Point) -> Result<Self> {
        let dt = p1.t - p0.t;
        if !(dt > 0. && p1.a > p0.a) {
            return Err("nonpositive slab".into());
        }
        let rate = cv(m.source.at_redshift(1. / pm.a - 1.))?.per_h_s;
        let mut weights: Vec<_> =
            m.mu.iter()
                .zip(&m.angular_weight)
                .map(|(&u, &w)| w * pm.ray(u).2)
                .collect();
        let wsum = sum(weights.iter().copied());
        for w in &mut weights {
            *w /= wsum;
        }
        let mut nodes = Vec::with_capacity(m.size());
        let mut segments = Vec::with_capacity(m.size() + 32);
        let mut cross = 0;
        let mut err = 0_f64;
        let mut tilt = 0_f64;
        let atomic = AtomicProvider::reference();
        let c = HHeModel::controlled_fixture();
        let kt = c.kb_erg_k / c.ev_erg * 50000.;
        for (ray, &mu) in m.mu.iter().enumerate() {
            let (d0, v0, _) = p0.ray(mu);
            let (d1, v1, _) = p1.ray(mu);
            if !(d0 > d1 && v0 < 0. && v1 < 0.) {
                return Err("nonmonotone characteristic".into());
            }
            let mut ids: [Vec<usize>; 3] = std::array::from_fn(|_| Vec::new());
            for &q in &m.q {
                let first = segments.len();
                let e0 = q * d0;
                let e1 = q * d1;
                if e1 >= CUT[3] || e0 <= CUT[0] {
                    nodes.push(Node {
                        first,
                        last: first,
                        boundary: e1 <= CUT[0],
                    });
                    continue;
                }
                let f = |x: f64| q * hermite(d0, d1, dt * v0, dt * v1, x);
                let mut edges = vec![(0., e0), (1., e1)];
                for &cut in &CUT {
                    if e0 > cut && e1 < cut {
                        edges.push((crossing(&f, cut), cut));
                        cross += 1;
                    }
                }
                edges.sort_by(|x, y| x.0.total_cmp(&y.0));
                for z in edges.windows(2) {
                    let (lo, el) = z[0];
                    let (hi, eh) = z[1];
                    let e = 0.5 * (el + eh);
                    if e < CUT[0] || e > CUT[3] || hi <= lo {
                        continue;
                    }
                    let t = 0.5 * (lo + hi);
                    let a = hermite(p0.a, p1.a, p0.a * p0.h * dt, p1.a * p1.h * dt, t);
                    let nh = m.nh0 / a.powi(3);
                    let mut op = [0.; 3];
                    for k in 0..3 {
                        op[k] = C * nh * dt * (hi - lo) * cv(atomic.cross_section(spec(k), e))?;
                    }
                    let w = (hi - lo) * e * e * e / (e / kt).exp_m1() * 2. * (m.dlog * 0.5).sinh();
                    let i = segments.len();
                    segments.push(Segment {
                        e0: el,
                        e1: eh,
                        opacity: op,
                        source: 0.,
                        weight: w,
                        duration: hi - lo,
                    });
                    ids[class(e)].push(i);
                }
                nodes.push(Node {
                    first,
                    last: segments.len(),
                    boundary: e1 <= CUT[0],
                });
            }
            for k in 0..3 {
                // Integrate the smooth blackbody on piecewise-linear source hats in each
                // physical threshold class. Edge portions attach to the nearest admissible
                // node; the following positive tilt restores the class first moment.
                if m.source_mode != 0 {
                    hat_weights(
                        &mut segments,
                        &mut ids[k],
                        CUT[k],
                        CUT[k + 1],
                        kt,
                        m.source_mode,
                    )?;
                }
                let n = rate * dt * weights[ray] * m.source_mom[k][0];
                let u = rate * dt * weights[ray] * m.source_mom[k][1];
                let (er, l) = project(&mut segments, &ids[k], n, u)?;
                err = err.max(er);
                tilt = tilt.max(l);
            }
        }
        let source_n = sum(segments.iter().map(|x| x.source));
        let source_u = sum(segments.iter().map(|x| x.source * x.energy()));
        let er = (source_n / (rate * dt) - 1.)
            .abs()
            .max((source_u / (rate * dt * sum(m.source_mom.iter().map(|x| x[1]))) - 1.).abs());
        if er > 1e-12 {
            return Err("global source quadrature moment".into());
        }
        Ok(Self {
            nodes,
            segments,
            source_n,
            source_u,
            crossings: cross,
            source_moment_error: err.max(er),
            max_tilt: tilt,
        })
    }
}
#[derive(Clone, Debug, Default)]
pub struct Radiation {
    pub stock: Vec<f64>,
    pub gamma: [f64; 3],
    pub heat: [f64; 3],
    pub source_n: f64,
    pub source_u: f64,
    pub boundary_n: f64,
    pub boundary_u: f64,
    pub work: f64,
    pub absorbed_old: f64,
    pub absorbed_new: f64,
    pub memory_defect: f64,
    pub max_tau: f64,
}
/// A single common midpoint abundance, exact frozen per-segment absorption,
/// continuous source age and linear energy work. The gas owner receives
/// time-integrated rates per absorber, not separate fitted heating terms.
pub fn evaluate(
    old: &[f64],
    slabs: &[Slab],
    frac: [f64; 3],
    dt: f64,
    chi: [f64; 3],
) -> Result<Radiation> {
    let [x, y, z] = frac;
    let a = [1. - x, FHE * (1. - (y + z)), FHE * y];
    if a.iter().any(|v| !v.is_finite() || *v < 0.) || !(dt > 0.) {
        return Err("absorber midpoint".into());
    }
    let mut o = Radiation {
        stock: old.to_vec(),
        ..Default::default()
    };
    let mut inherited = old.to_vec();
    let mut fresh = vec![0.; old.len()];
    let mut maps = vec![Affine::identity(); old.len()];
    for slab in slabs {
        if slab.nodes.len() != old.len() {
            return Err("radiation shape".into());
        }
        o.source_n += slab.source_n;
        o.source_u += slab.source_u;
        for (i, node) in slab.nodes.iter().enumerate() {
            let mut n = o.stock[i];
            let mut h = inherited[i];
            let mut new = fresh[i];
            if node.first == node.last && n > 0. {
                return Err("stock outside active characteristic".into());
            }
            for seg in &slab.segments[node.first..node.last] {
                let tau = sum((0..3).map(|k| a[k] * seg.opacity[k]));
                o.max_tau = o.max_tau.max(tau);
                let v = advance(n, seg.source, tau)?;
                for k in 0..3 {
                    o.gamma[k] += seg.opacity[k] * v.mean;
                    o.heat[k] +=
                        seg.opacity[k] * ((seg.e0 - chi[k]) * v.mean + (seg.e1 - seg.e0) * v.first);
                }
                o.work += (seg.e0 - seg.e1) * v.mean;
                let old_removed = h * (-(-tau).exp_m1());
                o.absorbed_old += old_removed;
                // Independent nonnegative fresh-stock absorption rather than subtracting
                // the whole old contribution from the total after the history.
                let b = seg.source * v.source_survival;
                o.absorbed_new += new * (-(-tau).exp_m1()) + seg.source * tau * v.source_mean;
                h *= v.survival;
                new = new * v.survival + b;
                maps[i] = Affine { a: v.survival, b }.after(maps[i]);
                n = v.end;
            }
            if node.boundary {
                o.boundary_n += n;
                o.boundary_u += n * CUT[0];
                n = 0.;
                h = 0.;
                new = 0.;
                maps[i] = Affine { a: 0., b: 0. };
            }
            o.stock[i] = n;
            inherited[i] = h;
            fresh[i] = new;
        }
    }
    for (i, f) in maps.iter().enumerate() {
        o.memory_defect = o
            .memory_defect
            .max((f.apply(old[i]) - o.stock[i]).abs())
            .max((inherited[i] + fresh[i] - o.stock[i]).abs());
    }
    for k in 0..3 {
        o.gamma[k] /= dt;
        o.heat[k] *= EV / dt;
        if o.gamma[k] == 0. {
            o.heat[k] = 0.;
        }
    }
    if o.heat.iter().any(|x| !x.is_finite() || *x < 0.) {
        return Err("photo heat domain".into());
    }
    Ok(o)
}
impl Radiation {
    pub fn photo(&self) -> IgmPhotoInput {
        IgmPhotoInput {
            gamma_s: self.gamma,
            heat_erg_per_absorber_s: self.heat,
        }
    }
}

impl Slab {
    pub(crate) fn cohorts(
        m: &Model,
        p0: Point,
        p1: Point,
        labels: &[(usize, f64)],
        source: &[f64],
    ) -> Result<Self> {
        let dt = p1.t - p0.t;
        if !(dt > 0.) || labels.len() != source.len() {
            return Err("cohort slab domain".into());
        }
        let atomic = AtomicProvider::reference();
        let mut nodes = Vec::with_capacity(labels.len());
        let mut segments = Vec::with_capacity(labels.len());
        let mut crossings = 0;
        for (&(ray, q), &n) in labels.iter().zip(source) {
            let (d0, v0, _) = p0.ray(m.mu[ray]);
            let (d1, v1, _) = p1.ray(m.mu[ray]);
            if !(d0 > d1 && v0 < 0. && v1 < 0. && q > 0. && n >= 0.) {
                return Err("cohort characteristic domain".into());
            }
            let first = segments.len();
            let e0 = q * d0;
            let e1 = q * d1;
            if e1 >= CUT[3] || e0 <= CUT[0] {
                if n != 0. {
                    return Err("inactive source cohort".into());
                }
                nodes.push(Node {
                    first,
                    last: first,
                    boundary: e1 <= CUT[0],
                });
                continue;
            }
            let f = |x: f64| q * hermite(d0, d1, dt * v0, dt * v1, x);
            let mut edges = vec![(0., e0), (1., e1)];
            for &cut in &CUT {
                if e0 > cut && e1 < cut {
                    edges.push((crossing(&f, cut), cut));
                    crossings += 1;
                }
            }
            if n > 0. && (edges.len() != 2 || e0 > CUT[3] || e1 < CUT[0] || class(e0) != class(e1))
            {
                return Err("source cohort crosses threshold: refine age".into());
            }
            edges.sort_by(|x, y| x.0.total_cmp(&y.0));
            for z in edges.windows(2) {
                let (lo, el) = z[0];
                let (hi, eh) = z[1];
                let e = 0.5 * (el + eh);
                if e < CUT[0] || e > CUT[3] || hi <= lo {
                    continue;
                }
                let t = 0.5 * (lo + hi);
                let a = hermite(p0.a, p1.a, p0.a * p0.h * dt, p1.a * p1.h * dt, t);
                let nh = m.nh0 / a.powi(3);
                let mut op = [0.; 3];
                for k in 0..3 {
                    op[k] = C * nh * dt * (hi - lo) * cv(atomic.cross_section(spec(k), e))?;
                }
                segments.push(Segment {
                    e0: el,
                    e1: eh,
                    opacity: op,
                    source: n,
                    weight: 0.,
                    duration: hi - lo,
                });
            }
            nodes.push(Node {
                first,
                last: segments.len(),
                boundary: e1 <= CUT[0],
            });
        }
        let source_n = sum(segments.iter().map(|s| s.source));
        let source_u = sum(segments.iter().map(|s| s.source * s.energy()));
        let er = (source_n - sum(source.iter().copied())).abs() / source_n.max(1e-300);
        if er > 1e-12 {
            return Err("cohort source accounting".into());
        }
        Ok(Self {
            nodes,
            segments,
            source_n,
            source_u,
            crossings,
            source_moment_error: er,
            max_tilt: 0.,
        })
    }
}

/// Continuous invariant-q cell quadrature. Each label carries its dq weight.
/// Split every threshold in proper time; within a segment use the same
/// midpoint opacity and linear energy work as the cohort owner. Source
/// weights integrate the *continuous* stellar spectrum, with a separate
/// positive class N/U correction. No moving source centroid is required.
impl Slab {
    pub(crate) fn continuous_cells(
        m: &Model,
        p0: Point,
        p1: Point,
        pm: Point,
        labels: &[(usize, f64, f64)],
    ) -> Result<Self> {
        let dt = p1.t - p0.t;
        if dt <= 0. {
            return Err("cell time domain".into());
        }
        let atomic = AtomicProvider::reference();
        let c = HHeModel::controlled_fixture();
        let kt = c.kb_erg_k / c.ev_erg * 50000.;
        let rate = cv(m.source.at_redshift(1. / pm.a - 1.))?.per_h_s;
        let weights: Vec<_> =
            m.mu.iter()
                .zip(&m.angular_weight)
                .map(|(&mu, &w)| w * pm.ray(mu).2)
                .collect();
        let norm = sum(weights.iter().copied());
        let mut nodes = Vec::with_capacity(labels.len());
        let mut segments = Vec::with_capacity(labels.len() + 64);
        let mut ids: Vec<[Vec<usize>; 3]> = (0..m.mu.len())
            .map(|_| std::array::from_fn(|_| Vec::new()))
            .collect();
        let mut cross = 0;
        let mut max_err = 0_f64;
        let mut max_tilt = 0_f64;
        let clocks: Vec<_> = m.mu.iter().map(|&mu| (p0.ray(mu), p1.ray(mu))).collect();
        for &(ray, q, dq) in labels {
            let ((d0, v0, _), (d1, v1, _)) = clocks[ray];
            if !(d0 > d1 && v0 < 0. && v1 < 0. && q > 0. && dq >= 0.) {
                return Err("continuous characteristic domain".into());
            }
            let first = segments.len();
            let e0 = q * d0;
            let e1 = q * d1;
            if e1 >= CUT[3] || e0 <= CUT[0] {
                nodes.push(Node {
                    first,
                    last: first,
                    boundary: e1 <= CUT[0],
                });
                continue;
            }
            let f = |t| q * hermite(d0, d1, dt * v0, dt * v1, t);
            let mut edges = [(0., 0.); 6];
            edges[0] = (0., e0);
            edges[1] = (1., e1);
            let mut n = 2;
            for &cut in &CUT {
                if e0 > cut && e1 < cut {
                    edges[n] = (crossing(&f, cut), cut);
                    n += 1;
                    cross += 1;
                }
            }
            edges[..n].sort_unstable_by(|a, b| a.0.total_cmp(&b.0));
            for z in edges[..n].windows(2) {
                let (lo, el) = z[0];
                let (hi, eh) = z[1];
                let e = 0.5 * (el + eh);
                if e < CUT[0] || e > CUT[3] || hi <= lo {
                    continue;
                }
                let a = hermite(
                    p0.a,
                    p1.a,
                    p0.a * p0.h * dt,
                    p1.a * p1.h * dt,
                    0.5 * (lo + hi),
                );
                let nh = m.nh0 / a.powi(3);
                let mut op = [0.; 3];
                for k in 0..3 {
                    op[k] = C * nh * dt * (hi - lo) * cv(atomic.cross_section(spec(k), e))?;
                }
                let weight = dq * (e / q) * e * e / (e / kt).exp_m1() * (hi - lo);
                let j = segments.len();
                segments.push(Segment {
                    e0: el,
                    e1: eh,
                    opacity: op,
                    source: 0.,
                    weight,
                    duration: hi - lo,
                });
                if weight > 0. {
                    ids[ray][class(e)].push(j);
                }
            }
            nodes.push(Node {
                first,
                last: segments.len(),
                boundary: e1 <= CUT[0],
            });
        }
        for ray in 0..m.mu.len() {
            for k in 0..3 {
                let n = rate * dt * weights[ray] / norm * m.source_mom[k][0];
                let u = rate * dt * weights[ray] / norm * m.source_mom[k][1];
                let (err, tilt) = project(&mut segments, &ids[ray][k], n, u)?;
                max_err = max_err.max(err);
                max_tilt = max_tilt.max(tilt);
            }
        }
        let sn = sum(segments.iter().map(|s| s.source));
        let su = sum(segments.iter().map(|s| s.source * s.energy()));
        let en = sum(m.source_mom.iter().map(|v| v[1]));
        let er = (sn / (rate * dt) - 1.)
            .abs()
            .max((su / (rate * dt * en) - 1.).abs());
        if er > 1e-12 {
            return Err(format!("continuous source moment {er:e}"));
        }
        Ok(Self {
            nodes,
            segments,
            source_n: sn,
            source_u: su,
            crossings: cross,
            source_moment_error: max_err.max(er),
            max_tilt,
        })
    }
}
