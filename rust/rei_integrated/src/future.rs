//! Positive future-receiver compression and exact fixed-history reverse map.
//! Reference gas is used only to choose quadrature, not to advance live gas.
use crate::{
    cohort::{self, gauss2, Packet},
    cv,
    evolution::{binding, w, Ledger, State},
    moments::coeff,
    sum,
    transport::*,
    Result,
};
use rei_microphysics::{igm_state::IgmGasState, AtomicProvider, HHeModel};
use std::io::Write;
const START: f64 = 0.16094371180792133;
const END: f64 = 0.1615887759232985;
fn scalar(s: &str, k: &str) -> Result<f64> {
    s.split_once(&format!(" {k}: "))
        .ok_or_else(|| format!("missing {k}"))?
        .1
        .split([',', '}'])
        .next()
        .unwrap()
        .trim()
        .parse()
        .map_err(|_| format!("parse {k}"))
}
fn arr(s: &str, k: &str) -> Result<[f64; 3]> {
    let a = s
        .split_once(&format!(" {k}: ["))
        .ok_or_else(|| format!("missing {k}"))?
        .1
        .split(']')
        .next()
        .unwrap();
    let v: Vec<f64> = a
        .split(',')
        .map(|x| x.trim().parse::<f64>())
        .collect::<std::result::Result<_, _>>()
        .map_err(|_| format!("parse {k}"))?;
    v.try_into().map_err(|_| format!("shape {k}"))
}
pub fn seed(plus: bool) -> Result<(State, Vec<Packet>)> {
    let (s, p) = if plus {
        (
            include_str!("../../../research/r118c4bd_two_lane_20261202/window_PLUS/seed_state.txt"),
            include_str!("../../../research/r118c4bd_two_lane_20261202/window_PLUS/seed.csv"),
        )
    } else {
        (
            include_str!("../../../research/r118c4bd_two_lane_20261202/window_ZERO/seed_state.txt"),
            include_str!("../../../research/r118c4bd_two_lane_20261202/window_ZERO/seed.csv"),
        )
    };
    let l = Ledger {
        sn: scalar(s, "sn")?,
        su: scalar(s, "su")?,
        bn: scalar(s, "bn")?,
        bu: scalar(s, "bu")?,
        pw: scalar(s, "pw")?,
        tw: scalar(s, "tw")?,
        escape: scalar(s, "escape")?,
        cmb: scalar(s, "cmb")?,
        events: arr(s, "events")?,
        absorbed_u: scalar(s, "absorbed_u")?,
        old_abs: scalar(s, "old_abs")?,
        new_abs: scalar(s, "new_abs")?,
        #[cfg(feature = "vig-imex")]
        previous_interval_s: 0.,
        #[cfg(feature = "vig-imex")]
        previous_compton_erg_per_h_s: 0.,
    };
    let st = State {
        p: Point {
            a: scalar(s, "a")?,
            t: scalar(s, "t")?,
            b: scalar(s, "b")?,
            h: scalar(s, "h")?,
            s: scalar(s, "s")?,
        },
        gas: cv(IgmGasState::new(
            arr(s, "fractions")?,
            scalar(s, "w_erg_per_h")?,
        ))?,
        n: vec![],
        l,
        tau: scalar(s, "tau")?,
    };
    let mut out = vec![];
    for line in p.lines().skip(1) {
        let c: Vec<_> = line.split(',').collect();
        out.push(Packet {
            ray: c[0].parse().map_err(|_| "ray")?,
            q: c[1].parse().map_err(|_| "q")?,
            n: c[2].parse().map_err(|_| "N")?,
        });
    }
    if st.p.a != START || out.is_empty() {
        return Err("seed identity".into());
    }
    Ok((st, out))
}
pub fn history(plus: bool) -> Vec<[f64; 4]> {
    let s = if plus {
        include_str!("../../../research/r118c4bd_two_lane_20261202/window_fine_PLUS/w128_s1_c0.csv")
    } else {
        include_str!("../../../research/r118c4bd_two_lane_20261202/window_fine_ZERO/w128_s1_c0.csv")
    };
    s.lines()
        .skip(1)
        .map(|r| {
            let c: Vec<_> = r.split(',').collect();
            [
                c[0].parse().unwrap(),
                c[2].parse().unwrap(),
                c[3].parse().unwrap(),
                c[4].parse().unwrap(),
            ]
        })
        .collect()
}
fn frac(h: &[[f64; 4]], a: f64) -> [f64; 3] {
    let k = h.partition_point(|v| v[0] < a).clamp(1, h.len() - 1);
    let u = ((a - h[k - 1][0]) / (h[k][0] - h[k - 1][0])).clamp(0., 1.);
    std::array::from_fn(|j| h[k - 1][j + 1] + u * (h[k][j + 1] - h[k - 1][j + 1]))
}
pub fn targets(x: [f64; 3]) -> [f64; 3] {
    [1. - x[0], FHE * (1. - x[1] - x[2]), FHE * x[1]]
}
/// Exact linear absorption/heat map of the existing segment discretization,
/// frozen material state, per unit incoming photon. Heat in eV/H per photon.
pub fn node_map(s: &Slab, i: usize, a: [f64; 3], chi: [f64; 3]) -> Result<(f64, [f64; 6])> {
    let node = s.nodes[i];
    let mut surv = 1.;
    let mut r = [0.; 6];
    for v in &s.segments[node.first..node.last] {
        let tau = sum((0..3).map(|k| a[k] * v.opacity[k]));
        let [e, p, _, m, _] = coeff(tau)?;
        for k in 0..3 {
            let c = surv * a[k] * v.opacity[k];
            r[2 * k] += c * p;
            r[2 * k + 1] += c * ((v.e0 - chi[k]) * p + (v.e1 - v.e0) * m);
        }
        surv *= e;
    }
    if node.boundary {
        surv = 0.;
    }
    Ok((surv, r))
}
fn feature(m: &Model, pts: &[Point], h: &[[f64; 4]], p: &[Packet]) -> Result<Vec<f64>> {
    let chi = HHeModel::controlled_fixture().threshold_ev;
    let labels: Vec<_> = p.iter().map(|v| (v.ray, v.q)).collect();
    let zero = vec![0.; p.len()];
    let mut n: Vec<_> = p.iter().map(|v| v.n).collect();
    let mut f = vec![];
    for i in 0..pts.len() {
        let pt = pts[i];
        if i > 0 {
            let sl = Slab::cohorts(m, pts[i - 1], pt, &labels, &zero)?;
            let a = targets(frac(h, (pts[i - 1].a * pt.a).sqrt()));
            let mut r = [0.; 6];
            for j in 0..p.len() {
                let (v, k) = node_map(&sl, j, a, chi)?;
                for l in 0..6 {
                    r[l] += n[j] * k[l];
                }
                n[j] *= v;
            }
            f.extend(r);
            f.push(sum(n.iter().copied()));
        }
        let mut r = [0.; 6];
        let atom = AtomicProvider::reference();
        for (v, &n) in p.iter().zip(&n) {
            let e = v.q * pt.ray(m.mu[v.ray]).0;
            for k in 0..3 {
                let s = cv(atom.cross_section(spec(k), e))?;
                r[2 * k] += n * s;
                r[2 * k + 1] += n * s * (e - chi[k]);
            }
        }
        f.extend(r);
    }
    Ok(f)
}
#[derive(Default, Debug)]
pub struct Stats {
    pub accepted: usize,
    pub rejected: usize,
    pub err: f64,
}
fn reduce(
    m: &Model,
    pts: &[Point],
    h: &[[f64; 4]],
    p: &[Packet],
    tol: f64,
    out: &mut Vec<Packet>,
    st: &mut Stats,
) -> Result<()> {
    if p.len() <= 2 {
        out.extend_from_slice(p);
        return Ok(());
    }
    if let Some(g) = gauss2(p) {
        let a = feature(m, pts, h, p)?;
        let b = feature(m, pts, h, &g)?;
        let err = a
            .iter()
            .zip(&b)
            .map(|(&a, &b)| (a - b).abs() / a.abs().max(b.abs()).max(1e-290))
            .fold(0., f64::max);
        if err <= tol {
            st.accepted += 1;
            st.err = st.err.max(err);
            out.extend(g);
            return Ok(());
        }
    }
    st.rejected += 1;
    let mid = p.len() / 2;
    reduce(m, pts, h, &p[..mid], tol, out, st)?;
    reduce(m, pts, h, &p[mid..], tol, out, st)
}
pub fn compress(
    m: &Model,
    points: &[Point],
    i: usize,
    h: &[[f64; 4]],
    mut p: Vec<Packet>,
    tol: f64,
    st: &mut Stats,
) -> Result<Vec<Packet>> {
    let now = points[i];
    let before = cohort::inv(m, now, &p);
    p.retain(|x| x.n > 0.);
    p.sort_unstable_by(|a, b| a.ray.cmp(&b.ray).then_with(|| a.q.total_cmp(&b.q)));
    let last = points.len() - 1;
    let mut idx = vec![i];
    if i < last {
        idx.push(i + 1);
        for k in 1..=4 {
            idx.push(i + (last - i) * k / 4);
        }
    }
    idx.sort_unstable();
    idx.dedup();
    let pts: Vec<_> = idx.iter().map(|&j| points[j]).collect();
    let mut out = vec![];
    let mut j = 0;
    while j < p.len() {
        let ray = p[j].ray;
        let mu = m.mu[ray];
        let mut cuts: Vec<_> = points[i..]
            .iter()
            .flat_map(|v| CUT.map(|e| e / v.ray(mu).0))
            .collect();
        cuts.sort_by(f64::total_cmp);
        let key = |v: &Packet| {
            (
                ((v.q / CUT[0]).ln() / (460. / CUT[0]).ln() * 128.).floor() as i64,
                cuts.partition_point(|&x| x <= v.q),
            )
        };
        let k = key(&p[j]);
        let mut e = j + 1;
        while e < p.len() && p[e].ray == ray && key(&p[e]) == k {
            e += 1;
        }
        reduce(m, &pts, h, &p[j..e], tol, &mut out, st)?;
        j = e;
    }
    let after = cohort::inv(m, now, &out);
    if (before[0] - after[0]).abs() > 1e-12
        || (before[1] - after[1]).abs() > 1e-12 * before[1].max(1.)
    {
        return Err("future compression ledger".into());
    }
    Ok(out)
}
pub fn run(
    plus: bool,
    steps: usize,
    slabs: usize,
    mode: usize,
    tol: f64,
    mut out: impl Write,
) -> Result<()> {
    let m = Model::new(
        Case {
            shear: if plus { 0.01 } else { 0. },
            same_h: false,
        },
        32,
        8,
        32,
    )?;
    let (mut s, mut p) = seed(plus)?;
    let h = history(plus);
    let initial = w(m.initial_state()?.gas)? + binding(m.initial_state()?.gas);
    let mut points = vec![s.p];
    for i in 1..=steps {
        let a = if i == steps {
            END
        } else {
            START * ((END / START).ln() * i as f64 / steps as f64).exp()
        };
        points.push(m.next(*points.last().unwrap(), a)?);
    }
    writeln!(out,"a,time_s,xHII,xHeII,xHeIII,xe,T,N,U,Nres,Ures,photUres,packets,accepted,rejected,feature_err,root").map_err(|e|e.to_string())?;
    let mut st = Stats::default();
    for i in 0..=steps {
        let mut root = 0.;
        if i > 0 {
            let (q, pn) = cohort::step(&m, &s, &p, points[i].a, slabs)?;
            root = q.norm;
            s = q.state;
            s.n.clear();
            p = pn;
            p = match mode {
                0 => {
                    p.retain(|v| v.n > 0.);
                    p
                }
                1 => {
                    let pe = points[(i + 1).min(steps)];
                    let pm = if i == steps {
                        s.p
                    } else {
                        m.next(s.p, (s.p.a * pe.a).sqrt())?
                    };
                    cohort::compress(&m, s.p, pm, pe, p, 128, tol)?.0
                }
                2 => compress(&m, &points, i, &h, p, tol, &mut st)?,
                _ => return Err("mode".into()),
            };
        }
        let l = s.l;
        let iv = cohort::inv(&m, s.p, &p);
        let nh = m.nh0 / s.p.a.powi(3);
        let t = cv(s.gas.eos(nh, FHE * nh))?.temperature_k;
        let [x, y, z] = s.gas.fractions;
        let nr = iv[0] + sum(l.events) + l.bn - l.sn;
        let pr = iv[1] + l.absorbed_u + l.bu + l.pw - l.su;
        let ur = w(s.gas)? + binding(s.gas) + iv[1] + l.escape + l.bu + l.tw + l.pw
            - l.su
            - l.cmb
            - initial;
        if nr.abs() > 1e-8 * l.sn.max(1.)
            || pr.abs() > 1e-8 * l.su.max(1.)
            || ur.abs() > 1e-8 * l.su.max(1.)
            || root > 1e-13
        {
            return Err("live ledger".into());
        }
        let v = [
            s.p.a,
            s.p.t,
            x,
            y,
            z,
            x + FHE * (y + 2. * z),
            t,
            iv[0],
            iv[1],
            nr,
            ur,
            pr,
            p.len() as f64,
            st.accepted as f64,
            st.rejected as f64,
            st.err,
            root,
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
    }
    Ok(())
}
/// Reverse of the frozen receiver on all actual seed packets. No source or
/// gas Jacobian is hidden in this derivative. Compare direct native evaluate.
pub fn adjoint(plus: bool) -> Result<[f64; 10]> {
    let m = Model::new(
        Case {
            shear: if plus { 0.01 } else { 0. },
            same_h: false,
        },
        32,
        8,
        32,
    )?;
    let (s, p) = seed(plus)?;
    let h = history(plus);
    let labels: Vec<_> = p.iter().map(|v| (v.ray, v.q)).collect();
    let zero = vec![0.; p.len()];
    let mut pt = s.p;
    let chi = HHeModel::controlled_fixture().threshold_ev;
    let mut maps = vec![];
    let mut n: Vec<_> = p.iter().map(|v| v.n).collect();
    let n0 = n.clone();
    let mut direct = [0.; 6];
    let mut check = [0.; 6];
    let mut cross = 0;
    for row in &h[1..] {
        let pe = m.next(pt, row[0])?;
        let sl = Slab::cohorts(&m, pt, pe, &labels, &zero)?;
        cross += sl.crossings;
        let x = frac(&h, (pt.a * pe.a).sqrt());
        let a = targets(x);
        let dt = pe.t - pt.t;
        let r = evaluate(&n, std::slice::from_ref(&sl), x, dt, chi)?;
        let mut step = vec![];
        for j in 0..n.len() {
            let (sv, k) = node_map(&sl, j, a, chi)?;
            for z in 0..6 {
                direct[z] += n[j] * k[z];
            }
            step.push((sv, k));
        }
        for k in 0..3 {
            check[2 * k] += r.gamma[k] * dt * a[k];
            check[2 * k + 1] += r.heat[k] * dt / EV * a[k];
        }
        n = r.stock;
        maps.push(step);
        pt = pe;
    }
    let mut dual = vec![[0.; 6]; p.len()];
    for step in maps.iter().rev() {
        for (v, (sv, k)) in dual.iter_mut().zip(step) {
            for j in 0..6 {
                v[j] = k[j] + sv * v[j];
            }
        }
    }
    let rev: [f64; 6] = std::array::from_fn(|j| sum(dual.iter().zip(&n0).map(|(v, &n)| v[j] * n)));
    let err = (0..6)
        .map(|j| (direct[j] - rev[j]).abs() / direct[j].abs().max(1e-290))
        .fold(0., f64::max);
    let native = (0..6)
        .map(|j| (direct[j] - check[j]).abs() / direct[j].abs().max(1e-290))
        .fold(0., f64::max);
    let signed = |v: &[f64; 6]| v[1] - v[3] + v[5];
    let signed2 = sum(dual.iter().zip(&n0).map(|(v, &n)| (n * signed(v)).powi(2)));
    let diag = sum(dual
        .iter()
        .zip(&n0)
        .map(|(v, &n)| n * n * (v[1] * v[1] + v[3] * v[3] + v[5] * v[5])));
    Ok([
        p.len() as f64,
        maps.len() as f64,
        cross as f64,
        err,
        native,
        signed(&direct),
        signed(&rev),
        diag / signed2,
        direct[1],
        direct[3],
    ])
}

/// Full history research lane: limited horizon from a previous native
/// trajectory (selection oracle only). Gas and radiation are solved live.
/// Fixed physical lookahead in log(a) makes time refinements comparable.
pub fn run_full(
    plus: bool,
    steps: usize,
    slabs: usize,
    lookahead: f64,
    tol: f64,
    history_csv: &str,
    mut out: impl Write,
) -> Result<()> {
    let m = Model::new(
        Case {
            shear: if plus { 0.01 } else { 0. },
            same_h: false,
        },
        32,
        8,
        32,
    )?;
    let mut s = m.initial_state()?;
    s.n.clear();
    let mut p = vec![];
    let h: Vec<[f64; 4]> = history_csv
        .lines()
        .skip(1)
        .map(|r| {
            let c: Vec<_> = r.split(',').collect();
            [
                c[0].parse().unwrap(),
                c[2].parse().unwrap(),
                c[3].parse().unwrap(),
                c[4].parse().unwrap(),
            ]
        })
        .collect();
    if h.len() < 2 || h[0][0] != A0 || h.last().unwrap()[0] != A1 {
        return Err("full history selection support".into());
    }
    let initial = w(s.gas)? + binding(s.gas);
    let mut points = vec![s.p];
    for i in 1..=steps {
        let a = if i == steps {
            A1
        } else {
            A0 * ((A1 / A0).ln() * i as f64 / steps as f64).exp()
        };
        points.push(m.next(*points.last().unwrap(), a)?);
    }
    let mut st = Stats::default();
    let mut rhs = 0;
    let start = std::time::Instant::now();
    writeln!(out,"a,time_s,xHII,xHeII,xHeIII,xe,T,N,U,Nres,Ures,photUres,packets,accepted,rejected,feature_err,root,rhs").map_err(|e|e.to_string())?;
    for i in 0..=steps {
        let mut root = 0.;
        if i > 0 {
            let (q, pn) = cohort::step(&m, &s, &p, points[i].a, slabs)
                .map_err(|e| format!("step {i}: {e}"))?;
            root = q.norm;
            rhs += q.rhs;
            s = q.state;
            s.n.clear();
            let end = points
                .partition_point(|x| x.a <= s.p.a * lookahead.exp())
                .max((i + 2).min(points.len()))
                .min(points.len());
            p = compress(&m, &points[..end], i, &h, pn, tol, &mut st)?;
        }
        let l = s.l;
        let iv = cohort::inv(&m, s.p, &p);
        let nh = m.nh0 / s.p.a.powi(3);
        let t = cv(s.gas.eos(nh, FHE * nh))?.temperature_k;
        let [x, y, z] = s.gas.fractions;
        let nr = iv[0] + sum(l.events) + l.bn - l.sn;
        let pr = iv[1] + l.absorbed_u + l.bu + l.pw - l.su;
        let ur = w(s.gas)? + binding(s.gas) + iv[1] + l.escape + l.bu + l.tw + l.pw
            - l.su
            - l.cmb
            - initial;
        if nr.abs() > 1e-8 * l.sn.max(1.)
            || pr.abs() > 1e-8 * l.su.max(1.)
            || ur.abs() > 1e-8 * l.su.max(1.)
            || root > 1e-13
        {
            return Err(format!("full ledger at {i}"));
        }
        let v = [
            s.p.a,
            s.p.t,
            x,
            y,
            z,
            x + FHE * (y + 2. * z),
            t,
            iv[0],
            iv[1],
            nr,
            ur,
            pr,
            p.len() as f64,
            st.accepted as f64,
            st.rejected as f64,
            st.err,
            root,
            rhs as f64,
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
        if i % 512 == 0 {
            out.flush().map_err(|e| e.to_string())?;
            eprintln!(
                "{i}/{steps} packets={} elapsed={:.3}",
                p.len(),
                start.elapsed().as_secs_f64()
            );
        }
        if p.len() > 50000 {
            return Err("full packet cap".into());
        }
    }
    Ok(())
}

/// Coupled late-window native transport plus spectral free-free. The same
/// existing gross escape owner is replaced, not supplemented. Planck seed
/// at window start, no inherited distortion assumed.
pub fn run_ff(plus: bool, steps: usize, n: usize, xmax: f64, mut out: impl Write) -> Result<()> {
    use crate::evolution::FfState;
    let m = Model::new(
        Case {
            shear: if plus { 0.01 } else { 0. },
            same_h: false,
        },
        32,
        8,
        32,
    )?;
    let (mut s, mut p) = seed(plus)?;
    let h = history(plus);
    let initial = w(m.initial_state()?.gas)? + binding(m.initial_state()?.gas);
    let mut points = vec![s.p];
    for i in 1..=steps {
        let a = if i == steps {
            END
        } else {
            START * ((END / START).ln() * i as f64 / steps as f64).exp()
        };
        points.push(m.next(*points.last().unwrap(), a)?);
    }
    let mut f = FfState::new(n, xmax)?;
    let mut st = Stats::default();
    writeln!(out,"a,time_s,xHII,xHeII,xHeIII,xe,T,packets,ff_stock,ff_net,ff_gross,ff_emit,ff_abs,ff_work,ff_res,gas_photon_res,root,ff_tau,local_ff_defect").map_err(|e|e.to_string())?;
    for i in 0..=steps {
        let mut root = 0.;
        if i > 0 {
            let (q, pn) = cohort::step_ff(&m, &s, &p, points[i].a, 2, Some(&mut f))?;
            root = q.norm;
            s = q.state;
            s.n.clear();
            p = compress(&m, &points, i, &h, pn, 1e-8, &mut st)?;
        }
        let iv = cohort::inv(&m, s.p, &p);
        let l = s.l;
        let [x, y, z] = s.gas.fractions;
        let nh = m.nh0 / s.p.a.powi(3);
        let t = cv(s.gas.eos(nh, FHE * nh))?.temperature_k;
        let stock = f.energy(&m, s.p.a)?;
        let fr = stock + f.work - f.net;
        // Remove FF net from gross escape/CMB reservoir and replace with
        // actual distorted radiation stock and redshift work.
        let ur = w(s.gas)? + binding(s.gas) + iv[1] + l.escape + l.bu + l.tw + l.pw
            - l.su
            - l.cmb
            - initial
            + fr;
        if fr.abs() > 1e-10 || ur.abs() > 1e-8 * l.su.max(1.) || root > 1e-13 {
            return Err("FF live ledger".into());
        }
        let v = [
            s.p.a,
            s.p.t,
            x,
            y,
            z,
            x + FHE * (y + 2. * z),
            t,
            p.len() as f64,
            stock,
            f.net,
            f.gross,
            f.emit,
            f.abs,
            f.work,
            fr,
            ur,
            root,
            f.max_tau,
            f.max_defect,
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
    }
    Ok(())
}

/// Ground-continuum feedback split after the native implicit material step.
/// Existing Case-A capture/cooling accounts for births. Promote only the
/// positive compatible part of its escape budget to transported packets.
/// Internal N/U are separately exposed, so external source is not inflated.
pub fn run_ground(
    plus: bool,
    steps: usize,
    slabs: usize,
    order: usize,
    out: impl Write,
) -> Result<()> {
    run_ground_impl(plus, steps, slabs, order, None, out)
}
pub fn run_ground_ff(
    plus: bool,
    steps: usize,
    slabs: usize,
    order: usize,
    nff: usize,
    xmax: f64,
    out: impl Write,
) -> Result<()> {
    run_ground_impl(
        plus,
        steps,
        slabs,
        order,
        Some(crate::evolution::FfState::new(nff, xmax)?),
        out,
    )
}
fn run_ground_impl(
    plus: bool,
    steps: usize,
    slabs: usize,
    order: usize,
    mut ff: Option<crate::evolution::FfState>,
    mut out: impl Write,
) -> Result<()> {
    use crate::atomic_feedback::ground;
    use rei_microphysics::{axbi_rates::AxbiProvider, igm_state::IgmGasState};
    let m = Model::new(
        Case {
            shear: if plus { 0.01 } else { 0. },
            same_h: false,
        },
        32,
        8,
        32,
    )?;
    let (mut s, mut p) = seed(plus)?;
    let h = history(plus);
    let initial = w(m.initial_state()?.gas)? + binding(m.initial_state()?.gas);
    let mut points = vec![s.p];
    for i in 1..=steps {
        let a = if i == steps {
            END
        } else {
            START * ((END / START).ln() * i as f64 / steps as f64).exp()
        };
        points.push(m.next(*points.last().unwrap(), a)?);
    }
    let mut st = Stats::default();
    let mut internal_n = [0.; 3];
    let mut internal_u = [0.; 3];
    let mut max_nr = 0_f64;
    let mut max_hr = 0_f64;
    writeln!(out,"a,time_s,xHII,xHeII,xHeIII,xe,T,N,U,internalNHI,internalNHeI,internalNHeII,internalU,externalN,externalU,escapePhysical,Nres,Ures,photUres,maxNumberFraction,maxHeatFraction,packets,root,ffStock,ffNet,ffRes,ffEmit,ffGross,ffAbs,ffWork").map_err(|e|e.to_string())?;
    for i in 0..=steps {
        let mut root = 0.;
        if i > 0 {
            let old = s.clone();
            let (q, pn) = cohort::step_ff(&m, &s, &p, points[i].a, slabs, ff.as_mut())?;
            root = q.norm;
            s = q.state;
            s.n.clear();
            p = pn;
            let mid = m.next(old.p, (old.p.a * s.p.a).sqrt())?;
            let pre = cv(old.gas.adiabatic_to(old.p.a, mid.a))?;
            let chem = cv(s.gas.adiabatic_to(s.p.a, mid.a))?;
            let mg = cv(IgmGasState::new(
                std::array::from_fn(|j| 0.5 * (pre.fractions[j] + chem.fractions[j])),
                0.5 * (pre.w_erg_per_h + chem.w_erg_per_h),
            ))?;
            let nh = m.nh0 / mid.a.powi(3);
            let eos = cv(mg.eos(nh, FHE * nh))?;
            let [x, y, z] = mg.fractions;
            let ne = nh * (x + FHE * (y + 2. * z));
            let pref = [ne * x, ne * FHE * y, ne * FHE * z];
            let dt = s.p.t - old.p.t;
            let rates = cv(AxbiProvider.rates(eos.temperature_k))?;
            let weights: Vec<_> =
                m.mu.iter()
                    .zip(&m.angular_weight)
                    .map(|(&mu, &w)| w * s.p.ray(mu).2)
                    .collect();
            let ws = sum(weights.iter().copied());
            let mut emit = 0.;
            for k in 0..3 {
                let g = ground(k, eos.temperature_k, order)?;
                let nr = g.a / rates.rr_cm3_s[k];
                let hr = g.kinetic_ev * EV / rates.rr_cooling_erg_cm3_s[k];
                max_nr = max_nr.max(nr);
                max_hr = max_hr.max(hr);
                if nr > 1. || hr > 1. {
                    return Err("incompatible Case-A allocation".into());
                }
                for (e, alpha) in g.nodes {
                    let n = alpha * pref[k] * dt;
                    if n == 0. || e >= CUT[3] {
                        continue;
                    }
                    internal_n[k] += n;
                    internal_u[k] += n * e;
                    emit += n * e;
                    s.l.sn += n;
                    s.l.su += n * e;
                    // End-of-step birth; first-order age splitting is
                    // explicit and compared under refinement.
                    for (ray, &w) in weights.iter().enumerate() {
                        p.push(Packet {
                            ray,
                            q: e / s.p.ray(m.mu[ray]).0,
                            n: n * w / ws,
                        });
                    }
                }
            }
            if emit > s.l.escape - old.l.escape + 1e-12 {
                return Err("step escape allocation".into());
            }
            p = compress(&m, &points, i, &h, p, 1e-8, &mut st)?;
        }
        let iv = cohort::inv(&m, s.p, &p);
        let l = s.l;
        let [x, y, z] = s.gas.fractions;
        let nh = m.nh0 / s.p.a.powi(3);
        let t = cv(s.gas.eos(nh, FHE * nh))?.temperature_k;
        let ni = sum(internal_n);
        let ui = sum(internal_u);
        let sn = l.sn - ni;
        let su = l.su - ui;
        let esc = l.escape - ui;
        let nr = iv[0] + sum(l.events) + l.bn - sn - ni;
        let pr = iv[1] + l.absorbed_u + l.bu + l.pw - su - ui;
        let ur =
            w(s.gas)? + binding(s.gas) + iv[1] + esc + l.bu + l.tw + l.pw - su - l.cmb - initial;
        if esc < 0.
            || nr.abs() > 1e-8 * l.sn.max(1.)
            || ur.abs() > 1e-8 * l.su.max(1.)
            || pr.abs() > 1e-8 * l.su.max(1.)
            || root > 1e-13
        {
            return Err("ground live ledger".into());
        }
        let f = if let Some(f) = &ff {
            let e = f.energy(&m, s.p.a)?;
            let res = e + f.work - f.net;
            if res.abs() > 1e-10 {
                return Err("combined FF energy".into());
            }
            [e, f.net, res, f.emit, f.gross, f.abs, f.work]
        } else {
            [0.; 7]
        };
        let r = [
            s.p.a,
            s.p.t,
            x,
            y,
            z,
            x + FHE * (y + 2. * z),
            t,
            iv[0],
            iv[1],
            internal_n[0],
            internal_n[1],
            internal_n[2],
            ui,
            sn,
            su,
            esc,
            nr,
            ur,
            pr,
            max_nr,
            max_hr,
            p.len() as f64,
            root,
            f[0],
            f[1],
            f[2],
            f[3],
            f[4],
            f[5],
            f[6],
        ];
        writeln!(
            out,
            "{}",
            r.iter()
                .map(|x| format!("{x:.17e}"))
                .collect::<Vec<_>>()
                .join(",")
        )
        .map_err(|e| e.to_string())?;
    }
    Ok(())
}
