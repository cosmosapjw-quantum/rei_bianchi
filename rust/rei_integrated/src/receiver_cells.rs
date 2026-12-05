//! Positive invariant-momentum finite volume. Each ray/cell holds photon
//! number N and first q moment Q, preserving local energy N*<q>*D.
//! At every step split the quadrature in q at physical thresholds evaluated
//! at all slab endpoints/midpoints. Reconstruct a positive density by linear
//! moment correction or exponential tilt. This is a moment closure, not
//! an exact representation of unresolved spectrum.
use crate::{
    cv,
    diagnostics::gauss,
    evolution::{binding, w, State, Step},
    sum,
    transport::*,
    Result,
};
use rei_microphysics::AtomicProvider;
use std::io::Write;
#[derive(Clone, Copy, Default, Debug)]
pub struct Stock {
    pub n: f64,
    pub q: f64,
}
/// Positive normalized quadrature on arbitrary ordered nodes. A nonnegative
/// affine density is selected when feasible, otherwise exponential tilt.
pub fn project_mass(x: &[f64], weights: &[f64], n: f64, mean: f64) -> Result<Vec<f64>> {
    if x.len() != weights.len()
        || x.is_empty()
        || n < 0.
        || !n.is_finite()
        || !mean.is_finite()
        || x.windows(2).any(|v| v[1] <= v[0])
        || weights.iter().any(|v| !v.is_finite() || *v <= 0.)
    {
        return Err("projection domain".into());
    }
    if n == 0. {
        return Ok(vec![0.; x.len()]);
    }
    let lo = x[0];
    let hi = *x.last().unwrap();
    if mean < lo - 1e-13 || mean > hi + 1e-13 {
        return Err(format!("projection hull {mean:e} [{lo:e},{hi:e}]"));
    }
    if mean <= lo || mean >= hi || hi == lo {
        let mut w = vec![0.; x.len()];
        let j = if mean <= lo { 0 } else { x.len() - 1 };
        w[j] = n;
        return Ok(w);
    }
    let z = sum(weights.iter().copied());
    let u = sum(x.iter().zip(weights).map(|(a, b)| a * b)) / z;
    let var = sum(x.iter().zip(weights).map(|(a, b)| b * (a - u).powi(2))) / z;
    let b = (mean - u) / var;
    if b.is_finite() && 1. + b * (lo - u) >= 0. && 1. + b * (hi - u) >= 0. {
        return Ok(x
            .iter()
            .zip(weights)
            .map(|(x, w)| n * w / z * (1. + b * (x - u)))
            .collect());
    }
    let eval = |a: f64| -> (f64, f64, f64) {
        let pivot = if a > 0. { hi } else { lo };
        let mut q = [0.; 3];
        for (&x, &w) in x.iter().zip(weights) {
            let f = w * (a * (x - pivot)).exp();
            q[0] += f;
            q[1] += f * x;
            q[2] += f * x * x;
        }
        let mu = q[1] / q[0];
        (mu, (q[2] / q[0] - mu * mu).max(0.), q[0])
    };
    let mut a = 0.;
    let mut left = -1e16;
    let mut right = 1e16;
    for _ in 0..100 {
        let (mu, v, z) = eval(a);
        if (mu - mean).abs() < 3e-15 {
            let pivot = if a > 0. { hi } else { lo };
            return Ok(x
                .iter()
                .zip(weights)
                .map(|(&x, &w)| n * w * (a * (x - pivot)).exp() / z)
                .collect());
        }
        if mu < mean {
            left = a
        } else {
            right = a
        }
        let trial = a + (mean - mu) / v;
        a = if trial.is_finite() && trial > left && trial < right {
            trial
        } else {
            0.5 * (left + right)
        };
    }
    Err("positive moment tilt nonconvergence".into())
}
/// Preserve both moments separately on each old-time Verner fit interval.
const THRESHOLD_CLASS_MODE: usize = 8;

fn remap_by_threshold(
    q: &mut Vec<(f64, f64)>,
    vals: &mut Vec<f64>,
    active: &[usize],
    previous: &[(f64, f64, f64)],
    lo: f64,
    hi: f64,
    d0: f64,
) -> Result<usize> {
    let mut fallbacks = 0;
    // Positive stock must have an owner before moments can be remapped.
    for &(node, _, count) in previous {
        let e = d0 * node;
        if !count.is_finite() || count < 0. || (count > 0. && !(e >= CUT[0] && e < CUT[3])) {
            return Err("invalid or unowned prior threshold stock".into());
        }
    }
    for band in CUT.windows(2) {
        let within = |node: f64| {
            let energy = node * d0;
            energy >= band[0] && energy < band[1]
        };
        let selected: Vec<_> = active.iter().copied().filter(|&i| within(q[i].0)).collect();
        let mut mass = 0.;
        let mut moment = 0.;
        for &(node, _, count) in previous {
            if count > 0. && within(node) {
                mass += count;
                moment += count * node;
            }
        }
        if mass == 0. {
            continue;
        }
        let center = moment / mass;
        let x: Vec<_> = selected
            .iter()
            .map(|&i| (q[i].0 - lo) / (hi - lo))
            .collect();
        let weights: Vec<_> = selected.iter().map(|&i| q[i].1 / (hi - lo)).collect();
        match project_mass(&x, &weights, mass, (center - lo) / (hi - lo)) {
            Ok(projected) => {
                for (&i, count) in selected.iter().zip(projected) {
                    vals[i] = count;
                }
            }
            Err(_) => {
                // This label transports old stock and has zero emission quadrature weight.
                // Its invariant momentum preserves the old band's number and energy.
                if !center.is_finite() || !(lo..=hi).contains(&center) {
                    return Err(format!("invalid opacity-band mean {center:e}"));
                }
                if within(center) {
                    q.push((center, 0.));
                    vals.push(mass);
                } else {
                    // A rounded band mean may fall on the next threshold.
                    // Retain original carriers in the old band in that case.
                    for &(node, _, count) in previous {
                        if count > 0. && within(node) {
                            q.push((node, 0.));
                            vals.push(count);
                        }
                    }
                }
                fallbacks += 1;
            }
        }
    }
    Ok(fallbacks)
}

pub struct CellState {
    pub state: State,
    pub stock: Vec<Stock>,
    edges: Vec<f64>,
    pub fallback: usize,
    pub max_remap: f64,
    pub max_receiver_jump: f64,
    pub max_nodes: usize,
    pub gamma: [f64; 3],
    pub mode: usize,
    previous: Vec<Vec<(f64, f64, f64)>>,
    pub remaps: usize,
}
impl CellState {
    pub fn new(m: &Model, n: usize) -> Result<Self> {
        if !(32..=4096).contains(&n) {
            return Err("cell count".into());
        }
        let edges = (0..=n)
            .map(|i| CUT[0] * ((460. / CUT[0]).ln() * i as f64 / n as f64).exp())
            .collect();
        let mut state = m.initial_state()?;
        state.n.clear();
        Ok(Self {
            state,
            stock: vec![Stock::default(); n * m.mu.len()],
            edges,
            fallback: 0,
            max_remap: 0.,
            max_receiver_jump: 0.,
            max_nodes: 0,
            gamma: [0.; 3],
            mode: 0,
            previous: vec![Vec::new(); n * m.mu.len()],
            remaps: 0,
        })
    }
    pub fn inventory(&self, m: &Model) -> [f64; 2] {
        let nc = self.edges.len() - 1;
        [
            sum(self.stock.iter().map(|v| v.n)),
            sum(self
                .stock
                .iter()
                .enumerate()
                .map(|(i, v)| v.q * self.state.p.ray(m.mu[i / nc]).0)),
        ]
    }
    /// Construct new quadrature labels. No stock outside the currently
    /// surviving physical band is introduced by reconstruction.
    pub fn advance(&mut self, m: &Model, to: f64, nslab: usize, order: usize) -> Result<Step> {
        self.advance_peer(m, None, to, nslab, order)
    }
    fn advance_peer(
        &mut self,
        m: &Model,
        peer: Option<&Model>,
        to: f64,
        nslab: usize,
        order: usize,
    ) -> Result<Step> {
        if ![1, 2, 4].contains(&nslab)
            || !(2..=6).contains(&order)
            || to <= self.state.p.a
            || to > A1
        {
            return Err("cell step domain".into());
        }
        let old = &self.state;
        let mid = m.next(old.p, (old.p.a * to).sqrt())?;
        let end = m.next(old.p, to)?;
        let mut points = vec![old.p];
        let mut mids = Vec::new();
        for j in 1..=nslab {
            let prev = *points.last().unwrap();
            let a = if j == nslab {
                to
            } else {
                old.p.a * ((to / old.p.a).ln() * j as f64 / nslab as f64).exp()
            };
            let p = if j == nslab { end } else { m.next(prev, a)? };
            mids.push(m.next(prev, (prev.a * a).sqrt())?);
            points.push(p);
        }
        // For paired experiments both cases form exactly the same union
        // of canonical threshold locations in invariant q at common a.
        let mut joint = Vec::new();
        if let Some(other) = peer {
            for q in points.iter().chain(&mids) {
                for model in [m, other] {
                    let p = cv(model.bg.point_at_scale(q.a))?;
                    joint.push(Point {
                        a: p.a,
                        t: p.time_s,
                        b: p.b,
                        h: p.h_per_s,
                        s: p.s_per_s,
                    });
                }
            }
        }
        let ncell = self.edges.len() - 1;
        let quad = gauss(order);
        let mut labels = Vec::new();
        let mut old_n = Vec::new();
        let mut group = Vec::new();
        let mut fallback = 0;
        let mut remaps = 0;
        let mut max_remap = 0_f64;
        let atom = AtomicProvider::reference();
        let mut recon_g = [0.; 3];
        for (ray, &mu) in m.mu.iter().enumerate() {
            let d0 = old.p.ray(mu).0;
            let d1 = end.ray(mu).0;
            // Only cells with surviving initial stock or possible emission.
            let mut low = CUT[0] / d0;
            let mut high = CUT[3] / d1;
            let mut cuts = Vec::new();
            if peer.is_some() {
                low = f64::INFINITY;
                high = 0.;
                for p in &joint {
                    let d = p.ray(mu).0;
                    low = low.min(CUT[0] / d);
                    high = high.max(CUT[3] / d);
                    for &c in &CUT {
                        cuts.push(c / d);
                    }
                }
            } else {
                for p in points.iter().chain(&mids) {
                    let d = p.ray(mu).0;
                    for &c in &CUT {
                        cuts.push(c / d);
                    }
                }
            }
            cuts.sort_unstable_by(f64::total_cmp);
            cuts.dedup_by(|a, b| (*a - *b).abs() < 2e-14 * a.abs().max(b.abs()));
            for cell in 0..ncell {
                let g = ray * ncell + cell;
                let stock = self.stock[g];
                let lo = self.edges[cell];
                let hi = self.edges[cell + 1];
                if hi <= low || lo >= high {
                    if stock.n > 0. {
                        return Err("stock in inactive cell".into());
                    }
                    continue;
                }
                let mut bounds = vec![lo.max(low)];
                for &q in &cuts {
                    if q > lo.max(low) && q < hi.min(high) {
                        bounds.push(q);
                    }
                }
                bounds.push(hi.min(high));
                if self.mode == 2 {
                    bounds = vec![lo, hi];
                }
                bounds.sort_unstable_by(f64::total_cmp);
                bounds.dedup_by(|a, b| (*a - *b).abs() <= 2e-15 * a.abs().max(b.abs()));
                if bounds.len() < 2 {
                    return Err("degenerate cell".into());
                }
                let mean = if stock.n > 0. { stock.q / stock.n } else { 0. };
                let create = |b: &[f64]| -> Vec<(f64, f64)> {
                    let mut v = Vec::new();
                    for w in b.windows(2) {
                        let (l, h) = (w[0], w[1]);
                        for &(x, q) in &quad {
                            v.push((0.5 * (l + h) + 0.5 * (h - l) * x, 0.5 * (h - l) * q));
                        }
                    }
                    v.sort_unstable_by(|a, b| a.0.total_cmp(&b.0));
                    v
                };
                let mut q = create(&bounds);
                let active = |x: f64| x * d0 > CUT[0] && x * d0 < CUT[3];
                if stock.n > 0. && self.mode != 2 {
                    let v: Vec<_> = q.iter().filter(|x| active(x.0)).map(|x| x.0).collect();
                    if v.is_empty() || mean < v[0] || mean > *v.last().unwrap() {
                        if mean > lo.max(low) && mean < hi.min(high) && active(mean) {
                            bounds.push(mean);
                            bounds.sort_unstable_by(f64::total_cmp);
                            bounds.dedup_by(|a, b| *a == *b);
                            q = create(&bounds);
                        }
                    }
                }
                let mut vals = vec![0.; q.len()];
                if stock.n > 0. {
                    let prev = &self.previous[g];
                    let unchanged = self.mode != 0
                        && prev.len() == q.len()
                        && prev.iter().zip(&q).all(|(p, q)| {
                            p.0.to_bits() == q.0.to_bits() && p.1.to_bits() == q.1.to_bits()
                        });
                    if unchanged {
                        vals = prev.iter().map(|p| p.2).collect();
                    } else {
                        if self.mode == 2 {
                            return Err("fixed label identity changed".into());
                        }
                        remaps += 1;
                        let idx: Vec<_> = q
                            .iter()
                            .enumerate()
                            .filter(|(_, v)| active(v.0))
                            .map(|(i, _)| i)
                            .collect();
                        if self.mode == THRESHOLD_CLASS_MODE {
                            fallback +=
                                remap_by_threshold(&mut q, &mut vals, &idx, prev, lo, hi, d0)?;
                        } else {
                            let x: Vec<_> =
                                idx.iter().map(|&i| (q[i].0 - lo) / (hi - lo)).collect();
                            let weights: Vec<_> = idx.iter().map(|&i| q[i].1 / (hi - lo)).collect();
                            let v = project_mass(&x, &weights, stock.n, (mean - lo) / (hi - lo));
                            match v {
                                Ok(v) => {
                                    for (&i, &n) in idx.iter().zip(&v) {
                                        vals[i] = n;
                                    }
                                }
                                Err(_) => {
                                    // Exact point-mass fallback for an extreme mean not
                                    // representable on the positive quadrature support.
                                    if !(mean >= lo
                                        && mean <= hi
                                        && mean * d0 >= CUT[0]
                                        && mean * d0 <= CUT[3])
                                    {
                                        return Err(format!(
                                            "stock mean outside active hull {mean:e}"
                                        ));
                                    }
                                    q.push((mean, 0.));
                                    vals.push(stock.n);
                                    fallback += 1;
                                }
                            }
                        }
                    }
                    let nn = sum(vals.iter().copied());
                    let qq = sum(q.iter().zip(&vals).map(|(v, n)| v.0 * n));
                    let defect =
                        ((nn - stock.n).abs() / stock.n).max((qq - stock.q).abs() / stock.q);
                    if defect > 5e-12 {
                        return Err(format!("cell moment projection {defect:e}"));
                    }
                    max_remap = max_remap.max(defect);
                }
                for ((q, dq), n) in q.into_iter().zip(vals) {
                    if n > 0. {
                        for k in 0..3 {
                            recon_g[k] += n * cv(atom.cross_section(spec(k), q * d0))?;
                        }
                    }
                    labels.push((ray, q, dq));
                    old_n.push(n);
                    group.push(g);
                }
            }
        }
        let nf = C * m.nh0 / old.p.a.powi(3);
        let jump = (0..3)
            .map(|i| (recon_g[i] * nf - self.gamma[i]).abs())
            .fold(0., f64::max);
        let mut slabs = Vec::new();
        for j in 0..nslab {
            slabs.push(Slab::continuous_cells(
                m,
                points[j],
                points[j + 1],
                mids[j],
                &labels,
            )?);
        }
        let inv = |p: Point, n: &[f64]| {
            let d: Vec<_> = m.mu.iter().map(|&mu| p.ray(mu).0).collect();
            [
                sum(n.iter().copied()),
                sum(n.iter().zip(&labels).map(|(n, (r, q, _))| n * q * d[*r])),
            ]
        };
        let mut st = old.clone();
        st.n = old_n;
        let res = m.finish_step(&st, mid, end, &slabs, inv)?;
        let mut stock = vec![Stock::default(); self.stock.len()];
        let mut gamma = [0.; 3];
        let mut previous = vec![Vec::new(); stock.len()];
        let nf = C * m.nh0 / to.powi(3);
        for ((&(r, q, dq), &n), &g) in labels.iter().zip(&res.state.n).zip(&group) {
            if self.mode != 0 {
                previous[g].push((q, dq, n));
            }
            if !n.is_finite() || n < 0. {
                return Err("negative cell stock".into());
            }
            stock[g].n += n;
            stock[g].q += n * q;
            if n > 0. {
                for k in 0..3 {
                    gamma[k] += nf * n * cv(atom.cross_section(spec(k), q * end.ray(m.mu[r]).0))?;
                }
            }
        }
        let before = inv(end, &res.state.n);
        let after = [
            sum(stock.iter().map(|v| v.n)),
            sum(stock
                .iter()
                .enumerate()
                .map(|(i, v)| v.q * end.ray(m.mu[i / ncell]).0)),
        ];
        if (before[0] - after[0]).abs() > 1e-12 * before[0].max(1.)
            || (before[1] - after[1]).abs() > 1e-12 * before[1].max(1.)
        {
            return Err("cell aggregation ledger".into());
        }
        self.state = res.state.clone();
        self.state.n.clear();
        self.stock = stock;
        self.previous = previous;
        self.remaps += remaps;
        self.gamma = gamma;
        self.fallback += fallback;
        self.max_remap = self.max_remap.max(max_remap);
        self.max_receiver_jump = self.max_receiver_jump.max(jump);
        self.max_nodes = self.max_nodes.max(labels.len());
        Ok(res)
    }
}
/// Full native H/He gas coupling; same initial conditions and Case-A source.
pub fn run_mode(
    m: &Model,
    ncell: usize,
    steps: usize,
    nslab: usize,
    order: usize,
    mode: usize,
    out: &mut impl Write,
) -> Result<()> {
    let clock: Vec<_> = (0..=steps)
        .map(|i| {
            if i == steps {
                A1
            } else {
                A0 * ((A1 / A0).ln() * i as f64 / steps as f64).exp()
            }
        })
        .collect();
    evolve_on_clock(m, ncell, nslab, order, mode, clock, out)
}

/// Evolve the same coupled radiation and gas state on a supplied dimensionless
/// scale-factor clock. No special epoch or change of physical equations.
pub fn evolve_on_clock(
    m: &Model,
    ncell: usize,
    nslab: usize,
    order: usize,
    mode: usize,
    mut clock: Vec<f64>,
    out: &mut impl Write,
) -> Result<()> {
    if clock.first() != Some(&A0)
        || clock.last() != Some(&A1)
        || !clock.windows(2).all(|p| p[0].is_finite() && p[1] > p[0])
    {
        return Err("clock must increase from A0 to A1".into());
    }
    let paired = mode == 6 || mode == 7;
    let aligned = mode == 7 || (3..=5).contains(&mode);
    let mode = if paired {
        1
    } else if aligned {
        mode - 3
    } else {
        mode
    };
    let peer = if paired {
        if m.case.same_h || !(m.case.shear == 0. || m.case.shear == 0.01) {
            return Err("paired case domain".into());
        }
        Some(Model::new(
            Case {
                shear: if m.case.shear == 0. { 0.01 } else { 0. },
                same_h: false,
            },
            32,
            2 * m.mu.len(),
            32,
        )?)
    } else {
        None
    };
    if mode > 2 && mode != THRESHOLD_CLASS_MODE {
        return Err("mode".into());
    }
    let mut s = CellState::new(m, ncell)?;
    s.mode = mode;
    let initial = w(s.state.gas)? + binding(s.state.gas);
    let (mut rhs, mut cross) = (0usize, 0usize);
    #[cfg(feature = "vig-auto")]
    let mut full_retries = 0usize;
    let mut maxroot = 0_f64;
    let mut maxsource = 0_f64;
    let mut maxmemory = 0_f64;
    writeln!(out,"a,time_s,xHII,xHeII,xHeIII,xe,T,N,U,GammaH,GammaHeI,GammaHeII,sourceN,sourceU,Nres,Ures,photUres,tau_interval,rhs,crossings,maxRoot,maxSource,maxMemory,activeCells,maxNodes,fallback,maxRemap,maxReceiverJump,remaps").map_err(|e|e.to_string())?;
    let start = std::time::Instant::now();
    if aligned {
        // Same union of ZERO/PLUS inverse-time and fixed-a targets for both
        // backgrounds: identical scale-factor clock, direct native samples.
        let z = Model::new(
            Case {
                shear: 0.,
                same_h: false,
            },
            32,
            8,
            32,
        )?;
        let p = Model::new(
            Case {
                shear: 0.01,
                same_h: false,
            },
            32,
            8,
            32,
        )?;
        for row in include_str!("../../../research/rei_receiver_cells_20261202/queries.csv")
            .lines()
            .skip(1)
        {
            let (a, t) = row.split_once(',').ok_or("query shape")?;
            let a: f64 = a.parse().map_err(|_| "query a")?;
            let t: f64 = t.parse().map_err(|_| "query t")?;
            clock.push(a);
            clock.push(cv(z.bg.point_at_time(t))?.a);
            clock.push(cv(p.bg.point_at_time(t))?.a);
        }
        clock.sort_unstable_by(f64::total_cmp);
        clock.dedup_by(|a, b| (*a - *b).abs() < 1e-14 * a.abs().max(b.abs()));
    }
    let steps = clock.len() - 1;
    for (i, &a) in clock.iter().enumerate() {
        if i > 0 {
            let r = s
                .advance_peer(m, peer.as_ref(), a, nslab, order)
                .map_err(|e| format!("cell step {i}: {e}"))?;
            #[cfg(feature = "vig-auto")]
            { full_retries += usize::from(r.used_full_retry); }
            rhs += r.rhs;
            cross += r.crossings;
            maxroot = maxroot.max(r.norm);
            maxsource = maxsource.max(r.source_err);
            maxmemory = maxmemory.max(r.memory_err);
        }
        let p = s.state.p;
        let g = s.state.gas;
        let l = s.state.l;
        let iv = s.inventory(m);
        let nr = iv[0] + sum(l.events) + l.bn - l.sn;
        let pr = iv[1] + l.absorbed_u + l.bu + l.pw - l.su;
        let ur =
            w(g)? + binding(g) + iv[1] + l.escape + l.bu + l.tw + l.pw - l.su - l.cmb - initial;
        if nr.abs() >= 1e-8 * l.sn.max(1.)
            || pr.abs() >= 1e-8 * l.su.max(1.)
            || ur.abs() >= 1e-8 * l.su.max(1.)
        {
            return Err(format!("cell cumulative ledger {i} {nr:e} {ur:e} {pr:e}"));
        }
        let [x, y, z] = g.fractions;
        let nh = m.nh0 / p.a.powi(3);
        let t = cv(g.eos(nh, FHE * nh))?.temperature_k;
        let row = [
            p.a,
            p.t,
            x,
            y,
            z,
            x + FHE * (y + 2. * z),
            t,
            iv[0],
            iv[1],
            s.gamma[0],
            s.gamma[1],
            s.gamma[2],
            l.sn,
            l.su,
            nr,
            ur,
            pr,
            s.state.tau,
            rhs as f64,
            cross as f64,
            maxroot,
            maxsource,
            maxmemory,
            s.stock.iter().filter(|v| v.n > 0.).count() as f64,
            s.max_nodes as f64,
            s.fallback as f64,
            s.max_remap,
            s.max_receiver_jump,
            s.remaps as f64,
        ];
        writeln!(
            out,
            "{}",
            row.iter()
                .map(|v| format!("{v:.17e}"))
                .collect::<Vec<_>>()
                .join(",")
        )
        .map_err(|e| e.to_string())?;
        if i % 128 == 0 || i == steps {
            out.flush().map_err(|e| e.to_string())?;
            eprintln!(
                "cell {i}/{steps} a={:.8} x={x:.9} T={t:.6} nodes={} fallback={} seconds={:.3}",
                p.a,
                s.max_nodes,
                s.fallback,
                start.elapsed().as_secs_f64()
            );
        }
    }
    #[cfg(feature = "vig-auto")]
    eprintln!("vig-auto intervals={} explicit={} implicit_retry={} residual_calls={}",
              steps, steps-full_retries, full_retries, rhs);
    Ok(())
}

pub fn run(
    m: &Model,
    ncell: usize,
    steps: usize,
    nslab: usize,
    order: usize,
    out: &mut impl Write,
) -> Result<()> {
    run_mode(m, ncell, steps, nslab, order, 0, out)
}

#[cfg(test)]
mod threshold_class_tests {
    use super::*;

    #[test]
    fn endpoint_ownership_and_point_carrier() {
        let mut nodes = vec![];
        let mut vals = vec![];
        let top = CUT[3];
        assert!(remap_by_threshold(&mut nodes,&mut vals,&[],&[(top, 0., 1.)],
                                   top-1.,top,1.).is_err());
        let edge = CUT[1];
        let left = f64::from_bits(edge.to_bits()-1);
        let old = [(left,0.,1.),(edge,0.,1.)];
        let n = remap_by_threshold(&mut nodes,&mut vals,&[],&old,
                                   edge-1.,edge+1.,1.).unwrap();
        assert_eq!(n,2);
        assert_eq!(nodes,vec![(left,0.),(edge,0.)]);
        assert_eq!(vals,vec![1.,1.]);
        let left2=f64::from_bits(edge.to_bits()-2);
        let band_old=[(left,0.,5.),(left2,0.,1.)];
        nodes.clear(); vals.clear();
        let n=remap_by_threshold(&mut nodes,&mut vals,&[],&band_old,edge-1.,edge+1.,1.).unwrap();
        assert_eq!(n,1);
        assert!(nodes.iter().all(|p| p.0 < edge));
        assert_eq!(vals.iter().sum::<f64>(),6.);
    }

    #[test]
    fn class_number_and_moment_survive_an_edge_remap() {
        // One cell straddles the 24.59 eV He I edge. Above-edge stock
        // falls outside the new above-edge node hull and uses a point carrier.
        let old = [(24.1, 0.2, 1.), (24.5, 0.2, 3.), (24.8, 0.2, 2.)];
        let mut q = vec![(24.05, 0.2), (24.55, 0.2), (24.92, 0.2), (24.97, 0.2)];
        let mut stock = vec![0.; q.len()];
        let active = [0, 1, 2, 3];
        assert_eq!(
            remap_by_threshold(&mut q, &mut stock, &active, &old, 24., 25., 1.).unwrap(),
            1
        );
        assert!(stock.iter().all(|&n| n >= 0.));
        for band in CUT.windows(2) {
            let in_band = |e: f64| e >= band[0] && e < band[1];
            let moment = |power: i32| {
                let a: f64 = old
                    .iter()
                    .filter(|p| in_band(p.0))
                    .map(|p| p.2 * p.0.powi(power))
                    .sum();
                let b: f64 = q
                    .iter()
                    .zip(&stock)
                    .filter(|(p, _)| in_band(p.0))
                    .map(|(p, n)| n * p.0.powi(power))
                    .sum();
                (a - b).abs()
            };
            assert!(moment(0) < 2e-14 && moment(1) < 2e-13);
        }
        assert_eq!(q.last().unwrap().1, 0.);
    }
}
