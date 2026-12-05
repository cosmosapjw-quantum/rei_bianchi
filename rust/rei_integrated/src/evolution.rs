//! Preserve native Case-A point owner; replace only spectral/time discretization.
//! Split adiabatic expansion, implicit midpoint chemistry, exact segment source.
use crate::{cv, sum, transport::*, Result};
use rei_microphysics::spectral_ff::{blackbody_per_h, Exchange, SpectralFf};
use rei_microphysics::{
    axbi_rates::AxbiProvider,
    igm_state::{w_erg_per_h_to_ev, w_ev_per_h_to_erg, IgmGasState},
    igm_thermal::IgmPointRhs,
    HHeModel,
};
use std::io::Write;
#[cfg(feature = "vig-imex")]
#[path = "vig_imex.rs"]
mod vig_imex;
#[derive(Clone, Debug)]
pub struct FfState {
    pub spectrum: SpectralFf,
    pub net: f64,
    pub emit: f64,
    pub abs: f64,
    pub work: f64,
    pub gross: f64,
    pub max_tau: f64,
    pub max_defect: f64,
}
impl FfState {
    pub fn new(n: usize, xmax: f64) -> Result<Self> {
        Ok(Self {
            spectrum: cv(SpectralFf::new(1e-10, xmax, n))?,
            net: 0.,
            emit: 0.,
            abs: 0.,
            work: 0.,
            gross: 0.,
            max_tau: 0.,
            max_defect: 0.,
        })
    }
    pub fn energy(&self, m: &Model, a: f64) -> Result<f64> {
        cv(self
            .spectrum
            .energy(cv(blackbody_per_h(2.7255 / a, m.nh0 / a.powi(3)))?))
    }
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Ledger {
    pub sn: f64,
    pub su: f64,
    pub bn: f64,
    pub bu: f64,
    pub pw: f64,
    pub tw: f64,
    pub escape: f64,
    pub cmb: f64,
    pub events: [f64; 3],
    pub absorbed_u: f64,
    pub old_abs: f64,
    pub new_abs: f64,
    #[cfg(feature = "vig-imex")]
    pub previous_compton_erg_per_h_s: f64,
    #[cfg(feature = "vig-imex")]
    pub previous_interval_s: f64,
}
#[derive(Clone, Debug)]
pub struct State {
    pub p: Point,
    pub gas: IgmGasState,
    pub n: Vec<f64>,
    pub l: Ledger,
    pub tau: f64,
}
#[derive(Clone, Debug)]
pub struct Step {
    pub state: State,
    pub norm: f64,
    pub rhs: usize,
    #[cfg(feature = "vig-auto")]
    pub used_full_retry: bool,
    pub source_err: f64,
    pub source_tilt: f64,
    pub crossings: usize,
    pub memory_err: f64,
    pub max_tau: f64,
    pub local_n: f64,
    pub local_u: f64,
    pub local_events: f64,
}
pub(crate) fn binding(g: IgmGasState) -> f64 {
    let c = HHeModel::controlled_fixture().threshold_ev;
    let [x, y, z] = g.fractions;
    c[0] * x + FHE * (c[1] * y + (c[1] + c[2]) * z)
}
pub(crate) fn w(g: IgmGasState) -> Result<f64> {
    cv(w_erg_per_h_to_ev(g.w_erg_per_h))
}
fn gas(x: [f64; 4]) -> Result<IgmGasState> {
    cv(IgmGasState::new(
        [x[0], x[1], x[2]],
        cv(w_ev_per_h_to_erg(x[3]))?,
    ))
}
fn state_vec(g: IgmGasState) -> Result<[f64; 4]> {
    Ok([g.fractions[0], g.fractions[1], g.fractions[2], w(g)?])
}
#[cfg(feature = "vig-imex")]
use vig_imex::solve4;
#[cfg(not(feature = "vig-imex"))]
fn solve4(mut a: [[f64; 4]; 4], mut b: [f64; 4]) -> Result<[f64; 4]> {
    for k in 0..4 {
        let p = (k..4)
            .max_by(|&i, &j| a[i][k].abs().total_cmp(&a[j][k].abs()))
            .unwrap();
        if !a[p][k].is_finite() || a[p][k].abs() < 1e-30 {
            return Err("singular coupled Jacobian".into());
        }
        a.swap(k, p);
        b.swap(k, p);
        for i in k + 1..4 {
            let f = a[i][k] / a[k][k];
            for j in k..4 {
                a[i][j] -= f * a[k][j];
            }
            b[i] -= f * b[k];
        }
    }
    let mut x = [0.; 4];
    for i in (0..4).rev() {
        x[i] = (b[i] - sum((i + 1..4).map(|j| a[i][j] * x[j]))) / a[i][i];
    }
    Ok(x)
}
fn norm(r: [f64; 4], x0: [f64; 4], x: [f64; 4]) -> f64 {
    let scale = x0[3].abs().max(x[3].abs()).max(1e-6);
    #[cfg(feature = "vig-imex")]
    let ew = vig_imex::scaled_error_component(r[3], scale).abs();
    #[cfg(not(feature = "vig-imex"))]
    let ew = r[3].abs() / scale;
    r[0].abs()
        .max(r[1].abs())
        .max(r[2].abs())
        .max(ew)
}
impl Model {
    pub fn initial_state(&self) -> Result<State> {
        let p = self.initial()?;
        let nh = self.nh0 / p.a.powi(3);
        let gas = cv(IgmGasState::from_temperature(
            [2e-4, 0., 0.],
            nh,
            FHE * nh,
            T0,
        ))?;
        Ok(State {
            p,
            gas,
            n: vec![0.; self.size()],
            l: Ledger::default(),
            tau: 0.,
        })
    }
    pub fn step(&self, old: &State, to: f64, nslab: usize) -> Result<Step> {
        if ![1, 2, 4].contains(&nslab) || !(to > old.p.a && to <= A1) {
            return Err("step bounds".into());
        }
        let mid = self.next(old.p, (old.p.a * to).sqrt())?;
        let end = self.next(old.p, to)?;
        let mut slabs = vec![];
        let mut start = old.p;
        for j in 0..nslab {
            let a = if j + 1 == nslab {
                to
            } else {
                old.p.a * ((to / old.p.a).ln() * (j + 1) as f64 / nslab as f64).exp()
            };
            let en = if j + 1 == nslab {
                end
            } else {
                self.next(start, a)?
            };
            let md = self.next(start, (start.a * a).sqrt())?;
            slabs.push(Slab::new(self, start, en, md)?);
            start = en;
        }
        self.finish_step(old, mid, end, &slabs, |p, n| self.inventory(p, n))
    }
    pub(crate) fn finish_step<F>(
        &self,
        old: &State,
        mid: Point,
        end: Point,
        slabs: &[Slab],
        inventory: F,
    ) -> Result<Step>
    where
        F: Fn(Point, &[f64]) -> [f64; 2],
    {
        self.finish_step_ff(old, mid, end, slabs, inventory, None)
    }
    pub(crate) fn finish_step_ff<F>(
        &self,
        old: &State,
        mid: Point,
        end: Point,
        slabs: &[Slab],
        inventory: F,
        ff: Option<&mut FfState>,
    ) -> Result<Step>
    where
        F: Fn(Point, &[f64]) -> [f64; 2],
    {
        let mut calls = 0;
        #[cfg(feature = "vig-auto")]
        if ff.is_none() {
            if let Ok(trial) = self.solve_interval(old, mid, end, slabs, &inventory, None, true, &mut calls) {
                return Ok(trial);
            }
            // Both gas and photons are reconstructed from the last accepted state.
            let mut full = self.solve_interval(old, mid, end, slabs, inventory, None, false, &mut calls)?;
            full.used_full_retry = true;
            return Ok(full);
        }
        self.solve_interval(old, mid, end, slabs, inventory, ff, true, &mut calls)
    }
    fn solve_interval<F>(
        &self,
        old: &State,
        mid: Point,
        end: Point,
        slabs: &[Slab],
        inventory: F,
        ff: Option<&mut FfState>,
        _permit_split: bool,
        rhs_count: &mut usize,
    ) -> Result<Step>
    where
        F: Fn(Point, &[f64]) -> [f64; 2],
    {
        let ff_snapshot = ff.as_deref().cloned();
        let to = end.a;
        let dt = end.t - old.p.t;
        let source_err = slabs
            .iter()
            .map(|v| v.source_moment_error)
            .fold(0., f64::max);
        let source_tilt = slabs.iter().map(|v| v.max_tilt).fold(0., f64::max);
        let crossings = slabs.iter().map(|v| v.crossings).sum();
        let pre = cv(old.gas.adiabatic_to(old.p.a, mid.a))?;
        let x0 = state_vec(pre)?;
        let nh = self.nh0 / mid.a.powi(3);
        let c = HHeModel::controlled_fixture();
        let chi = c.threshold_ev;
        // Variable-step explicit AB2 at the midpoint, in the Lagrangian energy
        // coordinate w per H. Forward Euler starts the two-step method.
        // With spectral free-free enabled keep the existing native split.
        #[cfg(feature = "vig-imex")]
        let compton = if ff_snapshot.is_none() && _permit_split {
            let nold = self.nh0 / old.p.a.powi(3);
            let old_rhs = cv(AxbiProvider.point(&old.gas, nold, FHE*nold, 0.,
                                               2.7255/old.p.a, Default::default()))?.rhs;
            let start = old_rhs.cmb_to_gas_erg_cm3_s / nold;
            #[cfg(feature = "vig-auto")]
            {
                // Local Compton Jacobian in energy per H at fixed species and density.
                let mut shifted = old.gas;
                shifted.w_erg_per_h *= 1.01;
                let shifted_rhs = cv(AxbiProvider.point(&shifted, nold, FHE*nold, 0.,
                                            2.7255/old.p.a, Default::default()))?.rhs;
                let slope = (shifted_rhs.cmb_to_gas_erg_cm3_s / nold - start)
                                 / (shifted.w_erg_per_h - old.gas.w_erg_per_h);
                if !vig_imex::eligible_compton_split(dt, old.l.previous_interval_s, slope) {
                    return Err("Compton split stiffness or step-ratio guard".into());
                }
            }
            let midrate = if old.l.previous_interval_s > 0. {
                start + 0.5 * dt / old.l.previous_interval_s
                      * (start - old.l.previous_compton_erg_per_h_s)
            } else { start };
            Some((start, midrate))
        } else { None };
        let mut eval = |x: [f64; 4]| -> Result<(
            [f64; 4],
            Radiation,
            IgmPointRhs,
            Option<(SpectralFf, Exchange, f64)>,
        )> {
            *rhs_count += 1;
            gas(x)?;
            let mg = gas(std::array::from_fn(|k| 0.5 * (x0[k] + x[k])))?;
            let r = evaluate(&old.n, slabs, mg.fractions, dt, chi)?;
            let mut p =
                cv(AxbiProvider.point(&mg, nh, FHE * nh, 0., 2.7255 / mid.a, r.photo()))?.rhs;
            #[cfg(feature = "vig-imex")]
            if let Some((_, extrapolated)) = compton {
                let rate = extrapolated * nh;
                let change = rate - p.cmb_to_gas_erg_cm3_s;
                let eos = cv(mg.eos(nh, FHE * nh))?;
                p.cmb_to_gas_erg_cm3_s = rate;
                p.thermal_micro_erg_cm3_s += change;
                p.w_dt_erg_per_h_s += change / nh;
                p.temperature_dt_k_s += 2. * change / (3. * c.kb_erg_k
                                          * (nh + FHE * nh + eos.electron_density_cm3));
            }
            let mut spec = None;
            if let Some(f) = &ff_snapshot {
                let [x, y, z] = mg.fractions;
                let ion = x + FHE * (y + 4. * z);
                let z2 = if ion > 0. { 4. * FHE * z / ion } else { 0. };
                let t = cv(mg.eos(nh, FHE * nh))?.temperature_k;
                let tc = 2.7255 / mid.a;
                let bb = cv(blackbody_per_h(tc, nh))?;
                let gross = p.freefree_thermal_sink_erg_cm3_s * dt / (nh * EV);
                let mut sf = f.spectrum.clone();
                let q = cv(sf.advance(t, tc, z2, gross, bb, false))?;
                cv(p.apply_ff_exchange(&mg, nh, FHE * nh, dt, q))?;
                spec = Some((sf, q, gross));
            }
            let mut v = std::array::from_fn(|i| x[i] - x0[i]);
            for k in 0..3 {
                v[k] -= dt * p.fraction_dt[k];
            }
            v[3] -= dt * p.w_dt_erg_per_h_s / c.ev_erg;
            if v.iter().any(|x| !x.is_finite()) {
                return Err("nonfinite root".into());
            }
            Ok((v, r, p, spec))
        };
        let mut x = x0;
        let mut accepted = None;
        for _ in 0..50 {
            let (r, z, p, spec) = eval(x)?;
            let nu = norm(r, x0, x);
            if nu <= 1e-13 {
                accepted = Some((x, z, p, nu, spec));
                break;
            }
            let mut j = [[0.; 4]; 4];
            for k in 0..4 {
                let d = 1e-7 * x[k].abs().max(if k == 3 { 1e-6 } else { 1e-4 });
                let mut xp = x;
                xp[k] += d;
                let (p, sg) = match eval(xp) {
                    Ok((p, _, _, _)) => (p, 1.),
                    Err(_) => {
                        xp = x;
                        xp[k] -= d;
                        let (p, _, _, _) = eval(xp)?;
                        (p, -1.)
                    }
                };
                for i in 0..4 {
                    j[i][k] = (p[i] - r[i]) / (sg * d);
                }
            }
            let d = solve4(j, r.map(|v| -v))?;
            let mut alpha = 1.;
            let mut nx = None;
            for _ in 0..40 {
                let t = std::array::from_fn(|i| x[i] + alpha * d[i]);
                if let Ok((r, _, _, _)) = eval(t) {
                    if norm(r, x0, t) < nu {
                        nx = Some(t);
                        break;
                    }
                }
                alpha *= 0.5;
            }
            x = nx.ok_or_else(|| format!("coupled line search at a={} norm={nu:e}", old.p.a))?;
        }
        let (x, r, p, norm, spec) =
            accepted.ok_or_else(|| format!("coupled Newton at a={}", old.p.a))?;
        #[cfg(feature = "vig-auto")]
        if let Some((_, predicted)) = compton {
            let state_mid = gas(std::array::from_fn(|i| 0.5 * (x0[i] + x[i])))?;
            let native = cv(AxbiProvider.point(&state_mid, nh, FHE * nh, 0., 2.7255/mid.a,
                                               r.photo()))?.rhs;
            let exact = native.cmb_to_gas_erg_cm3_s / nh;
            let defect_ev = dt * (predicted - exact) / c.ev_erg;
            let mut full_residual = std::array::from_fn(|i| x[i] - x0[i]);
            for i in 0..3 {
                full_residual[i] -= dt * native.fraction_dt[i];
            }
            full_residual[3] -= dt * native.w_dt_erg_per_h_s / c.ev_erg;
            if !vig_imex::within_compton_defect(defect_ev, x0[3], x[3]) ||
                crate::evolution::norm(full_residual, x0, x) > 1e-8 {
                return Err("Compton split midpoint residual".into());
            }
        }
        let chem = gas(x)?;
        let g = cv(chem.adiabatic_to(mid.a, to))?;
        let mut l = old.l;
        #[cfg(feature = "vig-imex")]
        if let Some((rate, _)) = compton {
            l.previous_compton_erg_per_h_s = rate;
            l.previous_interval_s = dt;
        } else {
            // A rejected split, spectral exchange, or a restored snapshot must
            // not reuse a rate at an older, nonconsecutive time.
            l.previous_interval_s = 0.;
            l.previous_compton_erg_per_h_s = 0.;
        }
        let events = p.photo_events_cm3_s.map(|e| e * dt / nh);
        let absorbed = sum(events);
        let eu = p.photo_input_erg_cm3_s * dt / (nh * c.ev_erg);
        let escaped = p.escape_erg_cm3_s * dt / (nh * c.ev_erg);
        let cmb = p.cmb_to_gas_erg_cm3_s * dt / (nh * c.ev_erg);
        let tw = w(old.gas)? - w(pre)? + w(chem)? - w(g)?;
        let old_inv = inventory(old.p, &old.n);
        let new_inv = inventory(end, &r.stock);
        let local_n = new_inv[0] - old_inv[0] + absorbed + r.boundary_n - r.source_n;
        let local_u = new_inv[1] - old_inv[1] + eu + r.boundary_u + r.work - r.source_u;
        let ev_err = absorbed - r.absorbed_old - r.absorbed_new;
        let gas_energy =
            w(g)? - w(old.gas)? + binding(g) - binding(old.gas) + escaped + tw - eu - cmb;
        if local_n.abs() > 1e-10 * (old_inv[0] + r.source_n).max(1.)
            || local_u.abs() > 1e-9 * (old_inv[1] + r.source_u).max(1.)
            || gas_energy.abs() > 1e-10 * (r.source_u + old_inv[1]).max(1.)
            || ev_err.abs() > 1e-10 * (old_inv[0] + r.source_n).max(1.)
        {
            return Err(format!("local ledger at a={}: N={local_n:e} U={local_u:e} gas={gas_energy:e} ev={ev_err:e}",old.p.a));
        }
        l.sn += r.source_n;
        l.su += r.source_u;
        l.bn += r.boundary_n;
        l.bu += r.boundary_u;
        l.pw += r.work;
        l.tw += tw;
        l.escape += escaped;
        l.cmb += cmb;
        l.absorbed_u += eu;
        for k in 0..3 {
            l.events[k] += events[k];
        }
        l.old_abs += r.absorbed_old;
        l.new_abs += r.absorbed_new;
        let xe = |g: IgmGasState| g.fractions[0] + FHE * (g.fractions[1] + 2. * g.fractions[2]);
        let tau = old.tau
            + 0.5
                * dt
                * C
                * 6.6524587321e-25
                * self.nh0
                * (xe(old.gas) / old.p.a.powi(3) + xe(g) / to.powi(3));
        // Commit spectral state only after native gas, photon and event ledgers pass.
        if let (Some(f), Some((sf, q, gross))) = (ff, spec) {
            let e0 = f.energy(self, old.p.a)?;
            let em = f.energy(self, mid.a)?;
            let bb = cv(blackbody_per_h(2.7255 / mid.a, nh))?;
            let en = cv(sf.energy(bb))?;
            let e1 = cv(sf.energy(cv(blackbody_per_h(
                2.7255 / end.a,
                self.nh0 / end.a.powi(3),
            ))?))?;
            let df = (en - em - q.net).abs();
            if df > 2e-12 * (en.abs() + em.abs() + q.net.abs()).max(1.) {
                return Err("FF spectral energy ledger".into());
            }
            f.spectrum = sf;
            f.net += q.net;
            f.emit += q.emission;
            f.abs += q.emission - q.net;
            f.gross += gross;
            f.work += e0 - em + en - e1;
            f.max_tau = f.max_tau.max(q.max_tau);
            f.max_defect = f.max_defect.max(df);
        }
        Ok(Step {
            state: State {
                p: end,
                gas: g,
                n: r.stock,
                l,
                tau,
            },
            norm,
            rhs: *rhs_count,
            #[cfg(feature = "vig-auto")]
            used_full_retry: false,
            source_err,
            source_tilt,
            crossings,
            memory_err: r.memory_defect,
            max_tau: r.max_tau,
            local_n,
            local_u,
            local_events: ev_err,
        })
    }
    pub fn run(&self, steps: usize, nslab: usize, out: &mut impl Write) -> Result<()> {
        if steps == 0 {
            return Err("zero steps".into());
        }
        let mut s = self.initial_state()?;
        let initial = w(s.gas)? + binding(s.gas);
        let mut rhs = 0usize;
        let (
            mut max_src,
            mut max_tilt,
            mut max_mem,
            mut max_tau,
            mut max_root,
            mut max_ln,
            mut max_lu,
            mut max_ev,
        ) = (0_f64, 0_f64, 0_f64, 0_f64, 0_f64, 0_f64, 0_f64, 0_f64);
        let mut cross = 0usize;
        writeln!(out,"a,time_s,xHII,xHeII,xHeIII,xe,T,N,U,GammaH,GammaHeI,GammaHeII,sourceN,sourceU,boundaryN,boundaryU,work,photoH,photoHeI,photoHeII,Nres,Ures,photUres,oldAbs,newAbs,tau_interval,rhs,crossings,sourceErr,sourceTilt,memoryErr,maxTau,maxRoot,maxLocalN,maxLocalU,maxEvent").map_err(|e|e.to_string())?;
        let start = std::time::Instant::now();
        for i in 0..=steps {
            if i > 0 {
                let a = if i == steps {
                    A1
                } else {
                    A0 * ((A1 / A0).ln() * i as f64 / steps as f64).exp()
                };
                let q = self
                    .step(&s, a, nslab)
                    .map_err(|e| format!("step {i}/{steps}: {e}"))?;
                s = q.state;
                rhs += q.rhs;
                cross += q.crossings;
                max_src = max_src.max(q.source_err);
                max_tilt = max_tilt.max(q.source_tilt);
                max_mem = max_mem.max(q.memory_err);
                max_tau = max_tau.max(q.max_tau);
                max_root = max_root.max(q.norm);
                max_ln = max_ln.max(q.local_n.abs());
                max_lu = max_lu.max(q.local_u.abs());
                max_ev = max_ev.max(q.local_events.abs());
            }
            let inv = self.inventory(s.p, &s.n);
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
                return Err(format!("original ledger at {i}: {nr:e} {ur:e} {pr:e}"));
            }
            let g = self.gamma(s.p, &s.n)?;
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
                max_tilt,
                max_mem,
                max_tau,
                max_root,
                max_ln,
                max_lu,
                max_ev,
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
                    "step={i}/{steps} a={:.8} x={x:.9} T={t:.3} rhs={rhs} seconds={:.3}",
                    s.p.a,
                    start.elapsed().as_secs_f64()
                );
            }
        }
        let check = cv(self.bg.point_at_scale(A1))?;
        eprintln!(
            "DONE time_rel={:.5e} b_abs={:.5e} rhs={rhs}",
            (s.p.t / check.time_s - 1.).abs(),
            (s.p.b - check.b).abs()
        );
        Ok(())
    }
}

#[cfg(all(feature = "vig-auto", test))]
mod poly_tests {
    use super::*;
    #[test]
    fn local_slope_growth_and_energy_defect() {
        assert!(vig_imex::eligible_compton_split(0.1, 0.1, -1.));
        assert!(!vig_imex::eligible_compton_split(10., 10., -1.));
        assert!(!vig_imex::eligible_compton_split(0.1, 0.02, -1.));
        assert!(!vig_imex::eligible_compton_split(1., 0., f64::NAN));
        assert!(vig_imex::within_compton_defect(1e-11, 1., 1.));
        assert!(!vig_imex::within_compton_defect(1e-5, 1., 1.));
    }

    #[test]
    fn full_retry_uses_the_same_old_state() {
        let m = Model::new(Case{shear:0.01,same_h:false}, 256, 8, 32).unwrap();
        let mut old=m.initial_state().unwrap();
        let to=old.p.a*1.0001;
        let end=m.next(old.p,to).unwrap();
        let mid=m.next(old.p,(old.p.a*to).sqrt()).unwrap();
        // Force the guard by presenting a valid previous interval with large step growth.
        old.l.previous_interval_s=(end.t-old.p.t)/4.;
        let seed=old.clone();
        let a=m.step(&old,to,1).unwrap();
        assert!(a.used_full_retry);
        let slabs=[Slab::new(&m,old.p,end,mid).unwrap()];
        let mut calls=0;
        let direct=m.solve_interval(&old,mid,end,&slabs,|p,n|m.inventory(p,n),None,
                                    false,&mut calls).unwrap();
        assert_eq!(a.state.gas.w_erg_per_h.to_bits(),direct.state.gas.w_erg_per_h.to_bits());
        assert_eq!(a.state.gas.fractions,direct.state.gas.fractions);
        assert_eq!(a.state.n,direct.state.n);
        assert_eq!(a.state.l.previous_interval_s,0.);
        assert_eq!(old.n,seed.n);
        assert_eq!(old.l.previous_interval_s,seed.l.previous_interval_s);
    }
}
