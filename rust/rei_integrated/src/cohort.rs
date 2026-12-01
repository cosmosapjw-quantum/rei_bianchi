//! Matched emission cohorts; q moves only at explicit positive compression.
//! Compression checks actual receiver moments and threshold membership at
//! present and next two nodes, not an all-future or error-enclosure claim.
use crate::{
    cv,
    evolution::{binding, w, State, Step},
    sum,
    transport::*,
    Result,
};
use rei_microphysics::{AtomicProvider, HHeModel};
use std::io::Write;
#[derive(Clone, Copy, Debug)]
pub struct Packet {
    pub ray: usize,
    pub q: f64,
    pub n: f64,
}
pub(crate) fn inv(m: &Model, p: Point, x: &[Packet]) -> [f64; 2] {
    [
        sum(x.iter().map(|v| v.n)),
        sum(x.iter().map(|v| v.n * v.q * p.ray(m.mu[v.ray]).0)),
    ]
}
pub(crate) fn rates(m: &Model, p: Point, x: &[Packet]) -> Result<[f64; 3]> {
    let atom = AtomicProvider::reference();
    let mut r = [0.; 3];
    for v in x {
        let e = v.q * p.ray(m.mu[v.ray]).0;
        for k in 0..3 {
            r[k] += v.n * cv(atom.cross_section(spec(k), e))?;
        }
    }
    for x in &mut r {
        *x *= C * m.nh0 / p.a.powi(3);
    }
    Ok(r)
}
/// Gaussian quadrature of a positive discrete measure in normalized q.
/// Exact first four moments in real arithmetic; fail closed on degeneracy.
pub fn gauss2(x: &[Packet]) -> Option<[Packet; 2]> {
    if x.len() <= 2 {
        return None;
    }
    let lo = x.first()?.q;
    let hi = x.last()?.q;
    let width = hi - lo;
    if width <= 0. {
        return None;
    }
    let n = sum(x.iter().map(|v| v.n));
    if !(n > 0.) {
        return None;
    }
    let t = |v: &Packet| (v.q - lo) / width;
    let u = sum(x.iter().map(|v| v.n * t(v))) / n;
    let v = sum(x.iter().map(|v| v.n * (t(v) - u).powi(2))) / n;
    let c = sum(x.iter().map(|v| v.n * (t(v) - u).powi(3))) / n;
    if v <= 1e-20 {
        return None;
    }
    let b = u + c / v;
    let disc = (u - b).hypot(2. * v.sqrt());
    let l = (u + b - disc) * 0.5;
    let r = (u + b + disc) * 0.5;
    if !(0. <= l && l < u && u < r && r <= 1.) {
        return None;
    }
    let wl = n * (r - u) / (r - l);
    let wr = n - wl;
    let out = [
        Packet {
            ray: x[0].ray,
            q: lo + width * l,
            n: wl,
        },
        Packet {
            ray: x[0].ray,
            q: lo + width * r,
            n: wr,
        },
    ];
    if !(wl > 0. && wr > 0.) {
        return None;
    }
    // Check in scaled coordinate, retaining original on roundoff degeneracy.
    for k in 0..4 {
        let a = sum(x.iter().map(|v| v.n * t(v).powi(k)));
        let b = sum(out.iter().map(|v| v.n * t(v).powi(k)));
        if (a - b).abs() > 1e-11 * n {
            return None;
        }
    }
    Some(out)
}
fn cls(e: f64) -> usize {
    if e < CUT[0] {
        0
    } else {
        class(e) + 1
    }
}
fn feature(x: &[Packet], d: [f64; 3], atom: &AtomicProvider, chi: [f64; 3]) -> Result<[f64; 18]> {
    let mut f = [0.; 18];
    for v in x {
        for (i, &r) in d.iter().enumerate() {
            let e = v.q * r;
            for k in 0..3 {
                let s = cv(atom.cross_section(spec(k), e))?;
                f[6 * i + 2 * k] += v.n * s;
                f[6 * i + 2 * k + 1] += v.n * s * (e - chi[k]);
            }
        }
    }
    Ok(f)
}
fn reduce(
    x: &[Packet],
    d: [f64; 3],
    tol: f64,
    atom: &AtomicProvider,
    chi: [f64; 3],
    out: &mut Vec<Packet>,
    err: &mut f64,
) -> Result<()> {
    if x.len() <= 2 {
        out.extend_from_slice(x);
        return Ok(());
    }
    if let Some(g) = gauss2(x) {
        let a = feature(x, d, atom, chi)?;
        let b = feature(&g, d, atom, chi)?;
        let e = (0..18)
            .map(|i| (a[i] - b[i]).abs() / a[i].abs().max(1e-300))
            .fold(0., f64::max);
        if e <= tol {
            *err = err.max(e);
            out.extend(g);
            return Ok(());
        }
    }
    let mid = x.len() / 2;
    reduce(&x[..mid], d, tol, atom, chi, out, err)?;
    reduce(&x[mid..], d, tol, atom, chi, out, err)
}
pub fn compress(
    m: &Model,
    p: Point,
    pm: Point,
    pe: Point,
    mut x: Vec<Packet>,
    bins: usize,
    tol: f64,
) -> Result<(Vec<Packet>, f64)> {
    if bins == 0 || !tol.is_finite() || tol <= 0. {
        return Err("compression parameters".into());
    }
    let before = inv(m, p, &x);
    let atom = AtomicProvider::reference();
    let chi = HHeModel::controlled_fixture().threshold_ev;
    x.retain(|v| v.n > 0.);
    x.sort_unstable_by(|a, b| a.ray.cmp(&b.ray).then_with(|| a.q.total_cmp(&b.q)));
    let mut out = Vec::new();
    let mut error = 0_f64;
    let key = |v: &Packet, d: [f64; 3]| {
        let bin = ((v.q / CUT[0]).ln() / (460. / CUT[0]).ln() * bins as f64).floor() as i64;
        (bin, cls(v.q * d[0]), cls(v.q * d[1]), cls(v.q * d[2]))
    };
    let mut i = 0;
    while i < x.len() {
        let r = x[i].ray;
        let mu = m.mu[r];
        let d = [p.ray(mu).0, pm.ray(mu).0, pe.ray(mu).0];
        let k = key(&x[i], d);
        let mut j = i + 1;
        while j < x.len() && x[j].ray == r && key(&x[j], d) == k {
            j += 1;
        }
        reduce(&x[i..j], d, tol, &atom, chi, &mut out, &mut error)?;
        i = j;
    }
    let after = inv(m, p, &out);
    for i in 0..2 {
        if (before[i] - after[i]).abs() > 1e-12 * before[i].abs().max(1.) {
            return Err("compression N/U defect".into());
        }
    }
    Ok((out, error))
}
pub(crate) fn step(
    m: &Model,
    old: &State,
    pack: &[Packet],
    to: f64,
    nslab: usize,
) -> Result<(Step, Vec<Packet>)> {
    step_ff(m, old, pack, to, nslab, None)
}
pub(crate) fn step_ff(
    m: &Model,
    old: &State,
    pack: &[Packet],
    to: f64,
    nslab: usize,
    ff: Option<&mut crate::evolution::FfState>,
) -> Result<(Step, Vec<Packet>)> {
    let mid = m.next(old.p, (old.p.a * to).sqrt())?;
    let end = m.next(old.p, to)?;
    let mut points = vec![old.p];
    let mut mids = Vec::new();
    for j in 0..nslab {
        let a = if j + 1 == nslab {
            to
        } else {
            old.p.a * ((to / old.p.a).ln() * (j + 1) as f64 / nslab as f64).exp()
        };
        let p = *points.last().unwrap();
        let en = if j + 1 == nslab { end } else { m.next(p, a)? };
        mids.push(m.next(p, (p.a * a).sqrt())?);
        points.push(en);
    }
    let mut packets = pack.to_vec();
    let mut origins = vec![(usize::MAX, 0.); pack.len()];
    for j in 0..nslab {
        let p = points[j];
        let en = points[j + 1];
        let md = mids[j];
        let dt = en.t - p.t;
        let rate = cv(m.source.at_redshift(1. / md.a - 1.))?.per_h_s;
        let weights: Vec<_> =
            m.mu.iter()
                .zip(&m.angular_weight)
                .map(|(&mu, &w)| w * md.ray(mu).2)
                .collect();
        let wsum = sum(weights.iter().copied());
        for (ray, &weight) in weights.iter().enumerate() {
            let mu = m.mu[ray];
            let d = 0.5 * (p.ray(mu).0 + en.ray(mu).0);
            for c in &m.source.spectral_cells {
                packets.push(Packet {
                    ray,
                    q: c.energy_ev / d,
                    n: 0.,
                });
                origins.push((j, rate * dt * weight / wsum * c.photon_fraction));
            }
        }
    }
    let labels: Vec<_> = packets.iter().map(|v| (v.ray, v.q)).collect();
    let mut slabs = Vec::new();
    for j in 0..nslab {
        let src: Vec<_> = origins
            .iter()
            .map(|&(k, s)| if k == j { s } else { 0. })
            .collect();
        let sl = Slab::cohorts(m, points[j], points[j + 1], &labels, &src)?;
        let rate = cv(m.source.at_redshift(1. / mids[j].a - 1.))?.per_h_s
            * (points[j + 1].t - points[j].t);
        let energy = sum(m.source_mom.iter().map(|x| x[1]));
        if (sl.source_n / rate - 1.).abs() > 1e-12
            || (sl.source_u / (rate * energy) - 1.).abs() > 1e-12
        {
            return Err("cohort source N/U normalization".into());
        }
        slabs.push(sl)
    }
    let mut st = old.clone();
    st.n = packets.iter().map(|v| v.n).collect();
    let q = m.finish_step_ff(
        &st,
        mid,
        end,
        &slabs,
        |p, n| {
            [
                sum(n.iter().copied()),
                sum(n
                    .iter()
                    .zip(&labels)
                    .map(|(n, &(r, q))| n * q * p.ray(m.mu[r]).0)),
            ]
        },
        ff,
    )?;
    for (v, n) in packets.iter_mut().zip(&q.state.n) {
        v.n = *n;
    }
    Ok((q, packets))
}
impl Model {
    pub fn run_cohort(
        &self,
        steps: usize,
        nslab: usize,
        bins: usize,
        tol: f64,
        out: &mut impl Write,
    ) -> Result<()> {
        if steps == 0 || ![1, 2, 4].contains(&nslab) {
            return Err("cohort steps".into());
        }
        let mut s = self.initial_state()?;
        s.n.clear();
        let mut packets = Vec::new();
        let initial = w(s.gas)? + binding(s.gas);
        let (mut rhs, mut cross, mut max_pack) = (0usize, 0usize, 0usize);
        let (
            mut max_src,
            mut max_mem,
            mut max_tau,
            mut max_root,
            mut max_ln,
            mut max_lu,
            mut max_ev,
            mut max_cmp,
        ) = (0_f64, 0_f64, 0_f64, 0_f64, 0_f64, 0_f64, 0_f64, 0_f64);
        writeln!(out,"a,time_s,xHII,xHeII,xHeIII,xe,T,N,U,GammaH,GammaHeI,GammaHeII,sourceN,sourceU,boundaryN,boundaryU,work,photoH,photoHeI,photoHeII,Nres,Ures,photUres,oldAbs,newAbs,tau_interval,rhs,crossings,sourceErr,sourceTilt,memoryErr,maxTau,maxRoot,maxLocalN,maxLocalU,maxEvent,packets,maxPackets,compressionErr").map_err(|e|e.to_string())?;
        let start = std::time::Instant::now();
        let target = |i| {
            if i == steps {
                A1
            } else {
                A0 * ((A1 / A0).ln() * i as f64 / steps as f64).exp()
            }
        };
        for i in 0..=steps {
            if i > 0 {
                let (q, p) = step(self, &s, &packets, target(i), nslab)
                    .map_err(|e| format!("cohort step {i}: {e}"))?;
                s = q.state;
                s.n.clear();
                rhs += q.rhs;
                cross += q.crossings;
                max_src = max_src.max(q.source_err);
                max_mem = max_mem.max(q.memory_err);
                max_tau = max_tau.max(q.max_tau);
                max_root = max_root.max(q.norm);
                max_ln = max_ln.max(q.local_n.abs());
                max_lu = max_lu.max(q.local_u.abs());
                max_ev = max_ev.max(q.local_events.abs());
                let (pm, pe) = if i < steps {
                    let pe = self.next(s.p, target(i + 1))?;
                    (self.next(s.p, (s.p.a * pe.a).sqrt())?, pe)
                } else {
                    (s.p, s.p)
                };
                let (p, e) = compress(self, s.p, pm, pe, p, bins, tol)?;
                packets = p;
                max_cmp = max_cmp.max(e);
                max_pack = max_pack.max(packets.len());
                if packets.len() > 50000 {
                    return Err("cohort count cap".into());
                }
            }
            let inv = inv(self, s.p, &packets);
            let nh = self.nh0 / s.p.a.powi(3);
            let t = cv(s.gas.eos(nh, FHE * nh))?.temperature_k;
            let [x, y, z] = s.gas.fractions;
            let xe = x + FHE * (y + 2. * z);
            let l = s.l;
            let nr = inv[0] + sum(l.events) + l.bn - l.sn;
            let pr = inv[1] + l.absorbed_u + l.bu + l.pw - l.su;
            let ur = w(s.gas)? + binding(s.gas) + inv[1] + l.escape + l.bu + l.tw + l.pw
                - l.su
                - l.cmb
                - initial;
            if nr.abs() >= 1e-8 * l.sn.max(1.)
                || ur.abs() >= 1e-8 * l.su.max(1.)
                || pr.abs() >= 1e-8 * l.su.max(1.)
            {
                return Err(format!(
                    "cohort cumulative ledger {i}: {nr:e} {ur:e} {pr:e}"
                ));
            }
            let g = rates(self, s.p, &packets)?;
            let v = [
                s.p.a,
                s.p.t,
                x,
                y,
                z,
                xe,
                t,
                inv[0],
                inv[1],
                g[0],
                g[1],
                g[2],
                l.sn,
                l.su,
                l.bn,
                l.bu,
                l.pw,
                l.events[0],
                l.events[1],
                l.events[2],
                nr,
                ur,
                pr,
                l.old_abs,
                l.new_abs,
                s.tau,
                rhs as f64,
                cross as f64,
                max_src,
                0.,
                max_mem,
                max_tau,
                max_root,
                max_ln,
                max_lu,
                max_ev,
                packets.len() as f64,
                max_pack as f64,
                max_cmp,
            ];
            for (k, v) in v.iter().enumerate() {
                if k > 0 {
                    write!(out, ",").map_err(|e| e.to_string())?
                }
                write!(out, "{v:.17e}").map_err(|e| e.to_string())?
            }
            writeln!(out).map_err(|e| e.to_string())?;
            if i % 256 == 0 || i == steps {
                out.flush().map_err(|e| e.to_string())?;
                eprintln!(
                    "step={i}/{steps} a={:.8} x={x:.9} T={t:.3} rhs={rhs} pack={} seconds={:.3}",
                    s.p.a,
                    packets.len(),
                    start.elapsed().as_secs_f64()
                );
            }
        }
        Ok(())
    }
}

/// Common-state late-window experiment. Preparation is shared exactly within
/// each case; no compression lane retains every positive packet in the window.
pub fn run_matched_window(m: &Model, start: f64, end: f64, dir: &std::path::Path) -> Result<()> {
    run_matched_window_with(m, start, end, dir, false)
}
pub fn run_matched_window_with(
    m: &Model,
    start: f64,
    end: f64,
    dir: &std::path::Path,
    fine: bool,
) -> Result<()> {
    let mut s = m.initial_state()?;
    s.n.clear();
    let initial = w(s.gas)? + binding(s.gas);
    let mut packets = Vec::new();
    let target = |i: usize| A0 * ((A1 / A0).ln() * i as f64 / 4096.).exp();
    for i in 1..=4096 {
        let a = target(i).min(start);
        let (q, p) = step(m, &s, &packets, a, 2).map_err(|e| format!("preparation {i}: {e}"))?;
        s = q.state;
        s.n.clear();
        let pe = if a == start {
            s.p
        } else {
            m.next(s.p, target(i + 1).min(start))?
        };
        let pm = if a == start {
            s.p
        } else {
            m.next(s.p, (a * pe.a).sqrt())?
        };
        packets = compress(m, s.p, pm, pe, p, 128, 1e-8)?.0;
        if i % 512 == 0 {
            eprintln!("prepare i={i} a={} packets={}", s.p.a, packets.len());
        }
        if a == start {
            break;
        }
    }
    std::fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    let mut seed = std::io::BufWriter::new(
        std::fs::File::create(dir.join("seed.csv")).map_err(|e| e.to_string())?,
    );
    writeln!(seed, "ray,q,N").map_err(|e| e.to_string())?;
    for p in &packets {
        writeln!(seed, "{},{:.17e},{:.17e}", p.ray, p.q, p.n).map_err(|e| e.to_string())?;
    }
    seed.flush().map_err(|e| e.to_string())?;
    std::fs::write(dir.join("seed_state.txt"), format!("{s:?}\n")).map_err(|e| e.to_string())?;
    let lanes = if fine {
        vec![(128, 1, false)]
    } else {
        vec![
            (16, 2, false),
            (32, 2, false),
            (64, 2, false),
            (32, 2, true),
            (64, 2, true),
            (32, 1, false),
            (32, 4, false),
        ]
    };
    for (steps, slabs, compressed) in lanes {
        let name = format!("w{steps}_s{slabs}_c{}", usize::from(compressed));
        let clock = |i: usize| {
            if i == steps {
                end
            } else {
                start * ((end / start).ln() * i as f64 / steps as f64).exp()
            }
        };
        let mut a = s.clone();
        let mut p = packets.clone();
        let mut work = 0usize;
        let mut crossings = 0usize;
        let mut out = std::io::BufWriter::new(
            std::fs::File::create(dir.join(format!("{name}.csv"))).map_err(|e| e.to_string())?,
        );
        writeln!(out,"a,time_s,xHII,xHeII,xHeIII,xe,T,N,U,GammaH,GammaHeI,GammaHeII,tau_interval,Nres,Ures,photUres,sourceN,sourceU,photoH,photoHeI,photoHeII,packets,rhs,crossings,root").map_err(|e|e.to_string())?;
        let result = (|| -> Result<()> {
            for i in 0..=steps {
                let mut root = 0.;
                if i > 0 {
                    let (q, pn) = step(m, &a, &p, clock(i), slabs)?;
                    root = q.norm;
                    work += q.rhs;
                    crossings += q.crossings;
                    a = q.state;
                    a.n.clear();
                    p = pn;
                    if compressed {
                        let pe = if i < steps {
                            m.next(a.p, clock(i + 1))?
                        } else {
                            a.p
                        };
                        let pm = if i < steps {
                            m.next(a.p, (a.p.a * pe.a).sqrt())?
                        } else {
                            a.p
                        };
                        p = compress(m, a.p, pm, pe, p, 128, 1e-8)?.0;
                    } else {
                        p.retain(|v| v.n != 0.);
                    }
                }
                if p.len() > 50000 || p.iter().any(|v| !v.n.is_finite() || v.n < 0.) {
                    return Err("window packet cap/domain".into());
                }
                let iv = inv(m, a.p, &p);
                let l = a.l;
                let nr = iv[0] + sum(l.events) + l.bn - l.sn;
                let pr = iv[1] + l.absorbed_u + l.bu + l.pw - l.su;
                let ur = w(a.gas)? + binding(a.gas) + iv[1] + l.escape + l.bu + l.tw + l.pw
                    - l.su
                    - l.cmb
                    - initial;
                if nr.abs() >= 1e-8 * l.sn.max(1.)
                    || ur.abs() >= 1e-8 * l.su.max(1.)
                    || pr.abs() >= 1e-8 * l.su.max(1.)
                {
                    return Err(format!("window ledger {i} {nr:e} {ur:e} {pr:e}"));
                }
                let nh = m.nh0 / a.p.a.powi(3);
                let t = cv(a.gas.eos(nh, FHE * nh))?.temperature_k;
                let [x, y, z] = a.gas.fractions;
                let g = rates(m, a.p, &p)?;
                let row = [
                    a.p.a,
                    a.p.t,
                    x,
                    y,
                    z,
                    x + FHE * (y + 2. * z),
                    t,
                    iv[0],
                    iv[1],
                    g[0],
                    g[1],
                    g[2],
                    a.tau,
                    nr,
                    ur,
                    pr,
                    l.sn,
                    l.su,
                    l.events[0],
                    l.events[1],
                    l.events[2],
                    p.len() as f64,
                    work as f64,
                    crossings as f64,
                    root,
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
            }
            Ok(())
        })();
        out.flush().map_err(|e| e.to_string())?;
        std::fs::write(dir.join(format!("{name}.status")), format!("{result:?}\n"))
            .map_err(|e| e.to_string())?;
        eprintln!("{name} {result:?}");
    }
    Ok(())
}
