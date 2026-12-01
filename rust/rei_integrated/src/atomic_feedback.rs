//! REC Milne ground-continuum source in REI units and a disjoint feedback
//! ledger. Ground emission is not an extra Case-A recombination event.
//! No case-B substitution or missing RCT photon spectrum is invented.
use crate::{
    cohort::{self, Packet},
    cv,
    diagnostics::gauss,
    future::targets,
    sum,
    transport::*,
    Result,
};
use rei_microphysics::{axbi_rates::AxbiProvider, he_rct::RctSource, AtomicProvider, HHeModel};
use std::io::Write;
const KB: f64 = 1.380649e-16;
const H: f64 = 6.62607015e-27;
const ME: f64 = 9.1093837139e-28;
const MH: f64 = 1.67262192595e-24;
const MHE: f64 = 6.64647699e-24;
#[derive(Clone, Debug)]
pub struct Ground {
    pub a: f64,
    pub kinetic_ev: f64,
    pub photon_ev: f64,
    pub nodes: Vec<(f64, f64)>,
}
/// Maxwellian spontaneous Milne reciprocity. Cut at 60 kT; GL nodes
/// over dimensionless electron kinetic energy. Binding fit thresholds
/// and chemical energy are distinguished explicitly.
pub fn ground(k: usize, t: f64, order: usize) -> Result<Ground> {
    if k >= 3 || !t.is_finite() || t <= 0. || order < 4 {
        return Err("ground domain".into());
    }
    let mu = ME
        * if k == 0 {
            MH / (MH + ME)
        } else {
            MHE / (MHE + ME)
        };
    let g = [1., 0.25, 1.][k];
    let kt = KB * t / EV;
    let phase = g * (H * H / (2. * std::f64::consts::PI * mu * KB * t)).powf(1.5);
    let atom = AtomicProvider::reference();
    let chi = HHeModel::controlled_fixture().threshold_ev[k];
    let mut nodes = vec![];
    for (u, v) in gauss(order) {
        let x = 30. * (1. + u);
        let e = CUT[k] + kt * x;
        let nu = e * EV / H;
        let a = phase * 8. * std::f64::consts::PI / (C * C)
            * nu
            * nu
            * cv(atom.cross_section(spec(k), e))?
            * EV
            / H
            * kt
            * (-x).exp()
            * 30.
            * v;
        if !a.is_finite() || a < 0. {
            return Err("Milne source domain".into());
        }
        nodes.push((e, a));
    }
    let a = sum(nodes.iter().map(|v| v.1));
    let kinetic_ev = sum(nodes.iter().map(|v| v.1 * (v.0 - chi)));
    let photon_ev = sum(nodes.iter().map(|v| v.1 * v.0));
    if a <= 0. || (photon_ev - chi * a - kinetic_ev).abs() > 2e-14 * photon_ev {
        return Err("Milne moment ledger".into());
    }
    Ok(Ground {
        a,
        kinetic_ev,
        photon_ev,
        nodes,
    })
}
#[derive(Clone, Copy)]
pub struct Hist {
    pub p: Point,
    pub x: [f64; 3],
    pub t: f64,
}
pub fn parse(m: &Model, s: &str) -> Result<Vec<Hist>> {
    let mut h = vec![];
    let mut pt = m.initial()?;
    for (i, r) in s.lines().skip(1).enumerate() {
        let c: Vec<f64> = r
            .split(',')
            .map(str::parse)
            .collect::<std::result::Result<_, _>>()
            .map_err(|_| "history parse")?;
        if i == 0 && c[0] != A0 {
            let q = cv(m.bg.point_at_scale(c[0]))?;
            pt = Point {
                a: q.a,
                b: q.b,
                t: q.time_s,
                h: q.h_per_s,
                s: q.s_per_s,
            };
        }
        if c[0] > pt.a {
            pt = m.next(pt, c[0])?;
        }
        if (pt.t - c[1]).abs() > 1e4 {
            return Err("trajectory clock mismatch".into());
        }
        h.push(Hist {
            p: pt,
            x: [c[2], c[3], c[4]],
            t: c[6],
        });
    }
    if h.len() < 2 {
        return Err("empty history".into());
    }
    Ok(h)
}
pub fn midpoint(m: &Model, a: Hist, b: Hist) -> Result<Hist> {
    Ok(Hist {
        p: m.next(a.p, (a.p.a * b.p.a).sqrt())?,
        x: std::array::from_fn(|k| 0.5 * (a.x[k] + b.x[k])),
        t: 0.5 * (a.t + b.t),
    })
}
fn ion_pref(m: &Model, h: Hist) -> [f64; 3] {
    let [x, y, z] = h.x;
    let ne = m.nh0 / h.p.a.powi(3) * (x + FHE * (y + 2. * z));
    [ne * x, ne * FHE * y, ne * FHE * z]
}
/// Actual Case-A ownership audit along a native full trajectory.
pub fn audit(
    m: &Model,
    h: &[Hist],
    stride: usize,
    order: usize,
    mut out: impl Write,
) -> Result<()> {
    writeln!(out,"a,T,species,alpha_ground,alpha_case_a,kinetic_ground_ev,kinetic_case_a_ev,number_ratio,heat_ratio,allocated_per_h_s,energy_per_h_s,compatible").map_err(|e|e.to_string())?;
    for v in h.iter().step_by(stride) {
        let rates = cv(AxbiProvider.rates(v.t))?;
        let pref = ion_pref(m, *v);
        for k in 0..3 {
            let g = ground(k, v.t, order)?;
            let a = rates.rr_cm3_s[k];
            let en = rates.rr_cooling_erg_cm3_s[k] / EV;
            let row = [
                v.p.a,
                v.t,
                k as f64,
                g.a,
                a,
                g.kinetic_ev,
                en,
                g.a / a,
                g.kinetic_ev / en,
                pref[k] * g.a,
                pref[k] * g.photon_ev,
                if g.a <= a && g.kinetic_ev <= en {
                    1.
                } else {
                    0.
                },
            ];
            writeln!(
                out,
                "{}",
                row.iter()
                    .map(|x| format!("{x:.17e}"))
                    .collect::<Vec<_>>()
                    .join(",")
            )
            .map_err(|e| e.to_string())?;
        }
    }
    Ok(())
}
#[derive(Default)]
struct L {
    n: f64,
    u: f64,
    bn: f64,
    bu: f64,
    work: f64,
    abs: [f64; 3],
    heat: [f64; 3],
    tail_n: f64,
    tail_u: f64,
    max_n: f64,
    max_u: f64,
}
fn move_packets(
    m: &Model,
    p: &mut Vec<Packet>,
    a: Point,
    b: Point,
    x: [f64; 3],
    l: &mut L,
) -> Result<()> {
    if p.is_empty() {
        return Ok(());
    }
    let labs: Vec<_> = p.iter().map(|v| (v.ray, v.q)).collect();
    let old: Vec<_> = p.iter().map(|v| v.n).collect();
    let s = Slab::cohorts(m, a, b, &labs, &vec![0.; p.len()])?;
    let chi = HHeModel::controlled_fixture().threshold_ev;
    let dt = b.t - a.t;
    let r = evaluate(&old, &[s], x, dt, chi)?;
    let tar = targets(x);
    for k in 0..3 {
        l.abs[k] += r.gamma[k] * dt * tar[k];
        l.heat[k] += r.heat[k] * dt / EV * tar[k];
    }
    l.bn += r.boundary_n;
    l.bu += r.boundary_u;
    l.work += r.work;
    for (v, &n) in p.iter_mut().zip(&r.stock) {
        v.n = n;
    }
    p.retain(|v| v.n > 0.);
    Ok(())
}
/// Tracer on actual late-window gas. Midpoint births, explicit threshold
/// transfer, no feedback onto prescribed gas. Case-A ground count and energy
/// are a subset only where the independent owner compatibility gate holds.
pub fn tracer(
    m: &Model,
    h: &[Hist],
    stride: usize,
    order: usize,
    mut out: impl Write,
) -> Result<()> {
    let mut p = vec![];
    let mut l = L::default();
    let chi = HHeModel::controlled_fixture().threshold_ev;
    let mut compatible = 0;
    let mut reject = 0;
    writeln!(out,"a,N,photonU,birthN,birthU,absHI,absHeI,absHeII,heatHI,heatHeI,heatHeII,boundaryN,boundaryU,work,tailN,tailU,Nres,Ures,compatible,reject,packets").map_err(|e|e.to_string())?;
    let mut i = 0;
    while i + 1 < h.len() {
        let j = (i + stride).min(h.len() - 1);
        let a = h[i];
        let b = h[j];
        let c = midpoint(m, a, b)?;
        let dt = b.p.t - a.p.t;
        move_packets(m, &mut p, a.p, c.p, c.x, &mut l)?;
        let rates = cv(AxbiProvider.rates(c.t))?;
        let pref = ion_pref(m, c);
        let weights: Vec<_> =
            m.mu.iter()
                .zip(&m.angular_weight)
                .map(|(&mu, &w)| w * c.p.ray(mu).2)
                .collect();
        let ws = sum(weights.iter().copied());
        for k in 0..3 {
            let g = ground(k, c.t, order)?;
            if g.a <= rates.rr_cm3_s[k] && g.kinetic_ev * EV <= rates.rr_cooling_erg_cm3_s[k] {
                compatible += 1;
            } else {
                reject += 1;
            }
            for &(e, alpha) in &g.nodes {
                let n = alpha * pref[k] * dt;
                l.n += n;
                l.u += n * e;
                if e >= CUT[3] {
                    l.tail_n += n;
                    l.tail_u += n * e;
                    continue;
                }
                for (ray, &w) in weights.iter().enumerate() {
                    p.push(Packet {
                        ray,
                        q: e / c.p.ray(m.mu[ray]).0,
                        n: n * w / ws,
                    });
                }
            }
        }
        move_packets(m, &mut p, c.p, b.p, c.x, &mut l)?;
        let v = cohort::inv(m, b.p, &p);
        let nr = v[0] + sum(l.abs) + l.bn + l.tail_n - l.n;
        let ur =
            v[1] + sum(l.heat) + sum((0..3).map(|k| chi[k] * l.abs[k])) + l.bu + l.work + l.tail_u
                - l.u;
        l.max_n = l.max_n.max(nr.abs());
        l.max_u = l.max_u.max(ur.abs());
        if nr.abs() > 1e-10 * l.n.max(1.) || ur.abs() > 1e-10 * l.u.max(1.) {
            return Err("ground tracer ledger".into());
        }
        let r = [
            b.p.a,
            v[0],
            v[1],
            l.n,
            l.u,
            l.abs[0],
            l.abs[1],
            l.abs[2],
            l.heat[0],
            l.heat[1],
            l.heat[2],
            l.bn,
            l.bu,
            l.work,
            l.tail_n,
            l.tail_u,
            nr,
            ur,
            compatible as f64,
            reject as f64,
            p.len() as f64,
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
        i = j;
    }
    Ok(())
}
/// Source-conflict diagnostics only: integrate on common *valid* support.
pub fn rct(m: &Model, h: &[Hist]) -> Result<[f64; 6]> {
    let a = RctSource::Kf96Nominal.record();
    let b = RctSource::Gm25Constant.record();
    let mut out = [0.; 6];
    for v in h.windows(2) {
        let c = midpoint(m, v[0], v[1])?;
        let dt = v[1].p.t - v[0].p.t;
        let p = m.nh0 / c.p.a.powi(3) * FHE * (1. - c.x[0]) * c.x[2];
        if c.t >= a.minimum_k && c.t <= a.maximum_k {
            out[0] += p * a.coefficient_cm3_s * dt;
            out[2] += dt;
        }
        if c.t >= b.minimum_k && c.t <= b.maximum_k {
            out[1] += p * b.coefficient_cm3_s * dt;
            out[3] += dt;
        }
        if c.t >= a.minimum_k.max(b.minimum_k) && c.t <= a.maximum_k.min(b.maximum_k) {
            out[4] += p * a.coefficient_cm3_s * dt;
            out[5] += p * b.coefficient_cm3_s * dt;
        }
    }
    Ok(out)
}
