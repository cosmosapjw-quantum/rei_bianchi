//! Independent source-owner and kinetic witness routes. No physical admission.
use crate::{
    cv,
    moments::{advance, Affine},
    transport::*,
    Result,
};
use rei_microphysics::{
    axbi_rates::AxbiProvider,
    ff_balance::absorption_ratio_n,
    he_rct::{RctProvider, RctScenario, RctSource},
    igm_state::IgmGasState,
    igm_thermal::IgmPhotoInput,
    AtomicProvider, HHeModel, HHeState,
};
pub fn p4(x: f64) -> f64 {
    (35. * x.powi(4) - 30. * x * x + 3.) / 8.
}
/// Gauss-Legendre half-range quadrature, adapted from RKTE bianchi_witness.cpp.
pub fn gauss(n: usize) -> Vec<(f64, f64)> {
    let mut out = Vec::with_capacity(n);
    for i in 0..n {
        let mut x = (std::f64::consts::PI * (i as f64 + 0.75) / (n as f64 + 0.5)).cos();
        let f = |x: f64| {
            let (mut p, mut q) = (1., 0.);
            for j in 1..=n {
                let old = q;
                q = p;
                p = ((2 * j - 1) as f64 * x * q - (j - 1) as f64 * old) / j as f64;
            }
            let d = n as f64 * (x * p - q) / (x * x - 1.);
            (p, d)
        };
        for _ in 0..64 {
            let (p, d) = f(x);
            let dx = p / d;
            x -= dx;
            if dx.abs() < 2e-15 {
                break;
            }
        }
        let (_, d) = f(x);
        out.push((x, 2. / ((1. - x * x) * d * d)));
    }
    out
}
/// Two positive initial angular distributions with identical number and stress.
/// Propagate on actual prescribed REI geometry and compare a HeI receiver at
/// the threshold, integrating separately on either side of its angular event.
pub fn receiver_witness(m: &Model, n: usize) -> Result<[f64; 7]> {
    let atom = AtomicProvider::reference();
    let p = m.next(m.initial()?, 0.1)?;
    let q = CUT[1] / (A0 / p.a);
    let a = (2. * p.b).exp();
    let b = (-4. * p.b).exp();
    let cut = if (a - b).abs() > 1e-12 {
        ((a - 1.) / (a - b)).clamp(0., 1.).sqrt()
    } else {
        0.
    };
    let mut v = [0.; 7];
    let g = gauss(n);
    for (l, h) in [(0., cut), (cut, 1.)] {
        for &(u, w) in &g {
            let mu = l + 0.5 * (u + 1.) * (h - l);
            let w = w * 0.5 * (h - l);
            let p4 = p4(mu);
            let (d, _, _) = p.ray(mu);
            let e = q * d;
            let mu2 = (-4. * p.b).exp() * mu * mu / (d * p.a / A0).powi(2);
            let sig = cv(atom.cross_section(spec(1), e))?;
            v[0] += w * p4;
            v[1] += w * p4 * mu * mu;
            v[2] += w * p4 * d;
            v[3] += w * p4 * d * mu2;
            v[4] += w * sig * (1. + 0.5 * p4);
            v[5] += w * sig * (1. - 0.5 * p4);
            v[6] += w * if e >= CUT[1] { 1. } else { 0. };
        }
    }
    Ok(v)
}
/// Material-frame threshold/energy witness, using proper absorption optical
/// depth D times rest coefficient. A photon event is not a thermal-energy event.
pub fn tilt_witness(beta: f64, n: usize) -> Result<[f64; 4]> {
    let atom = AtomicProvider::reference();
    let g = (1. - beta * beta).sqrt().recip();
    let e = CUT[1];
    let chi = HHeModel::controlled_fixture().threshold_ev[1];
    let mut r = [0_f64; 4];
    let c = ((1. - CUT[1] / (g * e)) / beta).clamp(-1., 1.);
    for (l, h) in [(-1., c), (c, 1.)] {
        for &(u, w) in &gauss(n) {
            let mu = l + 0.5 * (u + 1.) * (h - l);
            let w = w * (h - l) * 0.25;
            let d = g * (1. - beta * mu);
            let em = d * e;
            let mm = (mu - beta) / (1. - beta * mu);
            let sig = cv(atom.cross_section(spec(1), em))?;
            let tau = d * sig / 1e-18;
            let removed = -(-tau).exp_m1() * w;
            r[0] += removed;
            r[1] += removed * (em - chi);
            r[2] += removed * chi;
            let el = g * em * (1. + beta * mm);
            let pl = g * em * (mm + beta);
            r[3] = r[3].max((el - e).abs().max((pl - e * mu).abs()) / e);
        }
    }
    Ok(r)
}
#[derive(Debug, Clone, Copy)]
pub struct AtomicRow {
    pub ff_gross: f64,
    pub ff_abs: f64,
    pub rct: [Option<f64>; 2],
    pub rct_binding: [Option<f64>; 2],
    pub ff_ratio: f64,
    pub charge_defect: f64,
    pub energy_defect: f64,
}
/// Consume the actual pinned H/He providers on history states. RCT is count
/// only. Its missing escaped-photon first moment is NOT assigned to gas heat.
/// Free-free absorption is an independent fixed-Planck-bath diagnostic.
pub fn atomic_row(m: &Model, a: f64, frac: [f64; 3], t: f64) -> Result<AtomicRow> {
    let nh = m.nh0 / a.powi(3);
    let nhe = nh * FHE;
    let gas = cv(IgmGasState::from_temperature(frac, nh, nhe, t))?;
    let eos = cv(gas.eos(nh, nhe))?;
    let mut model = HHeModel::controlled_fixture();
    model.n_h_cm3 = nh;
    model.n_he_cm3 = nhe;
    let hs = HHeState {
        fractions: frac,
        u_erg_cm3: eos.u_erg_cm3,
        photon_cm3: [0.; 3],
        escaped_erg_cm3: 0.,
    };
    let p = cv(AxbiProvider.point(&gas, nh, nhe, 0., 2.7255 / a, IgmPhotoInput::default()))?.rhs;
    let mut add = p;
    cv(add.add_ff_absorption(&gas, nh, nhe, 2.7255 / a, 2))?;
    let ion = nh * frac[0] + nhe * (frac[1] + 4. * frac[2]);
    let z2 = if ion > 0. {
        4. * nhe * frac[2] / ion
    } else {
        0.
    };
    let ratio = cv(absorption_ratio_n(t, 2.7255 / a, z2, 2, 512))?;
    let mut rct = [None; 2];
    let mut bind = [None; 2];
    for (i, s) in [RctSource::Kf96Nominal, RctSource::Gm25Constant]
        .into_iter()
        .enumerate()
    {
        let r = cv(RctProvider::new(
            s,
            RctScenario::W82GroundStateCommonTemperatureZeroDrift,
            true,
        ))?;
        if r.coefficient_cm3_s(t).is_ok() {
            let v = cv(r.events(&model, &hs))?;
            if v.free_electron_rate_cm3_s != 0. {
                return Err("RCT charge identity".into());
            }
            rct[i] = Some(v.event_rate_cm3_s / nh);
            bind[i] = Some(-v.chemical_energy_rate_erg_cm3_s / (nh * model.ev_erg));
        }
    }
    let s = p.species_chemical_cm3_s;
    let charge = (s[1] + s[3] + 2. * s[4] - s[5]).abs()
        / (s.iter().map(|x| x.abs()).sum::<f64>().max(1e-300));
    let energy = (p.thermal_micro_erg_cm3_s + p.binding_micro_erg_cm3_s + p.escape_erg_cm3_s
        - p.cmb_to_gas_erg_cm3_s
        - p.photo_input_erg_cm3_s)
        .abs()
        / (p.thermal_micro_erg_cm3_s.abs()
            + p.binding_micro_erg_cm3_s.abs()
            + p.escape_erg_cm3_s.abs()
            + p.cmb_to_gas_erg_cm3_s.abs())
        .max(1e-300);
    Ok(AtomicRow {
        ff_gross: p.freefree_thermal_sink_erg_cm3_s / (nh * model.ev_erg),
        ff_abs: add.ff_absorption_erg_cm3_s / (nh * model.ev_erg),
        ff_ratio: ratio,
        rct,
        rct_binding: bind,
        charge_defect: charge,
        energy_defect: energy,
    })
}
/// Actual time-varying diagonal optical receiver with affine memory.
pub fn memory_witness(m: &Model) -> Result<[f64; 4]> {
    let mut p = m.initial()?;
    let mut affine = Affine::identity();
    let (mut y, mut ab) = (0.1, 0.);
    let n = 256;
    let mut max = 0_f64;
    let mut cumulative = Vec::new();
    for i in 1..=n {
        let a = if i == n {
            0.2
        } else {
            A0 * ((A1 / A0).ln() * i as f64 / n as f64).exp()
        };
        let en = m.next(p, a)?;
        let mid = m.next(p, (p.a * a).sqrt())?;
        let sl = Slab::new(m, p, en, mid)?;
        let seg = sl
            .segments
            .iter()
            .max_by(|a, b| a.source.total_cmp(&b.source))
            .ok_or("empty slab")?;
        // One probe receiver, driven by actual source strengths and opacities.
        // A manufactured neutral fraction, not a full trajectory adjoint.
        let tau = seg.opacity[0] * 1e-5;
        let source = seg.source;
        let v = advance(y, source, tau)?;
        ab += v.removed;
        y = v.end;
        affine = Affine {
            a: v.survival,
            b: source * v.source_survival,
        }
        .after(affine);
        max = max.max((affine.apply(0.1) - y).abs());
        cumulative.push((tau, source));
        p = en;
    }
    let mut y2 = 0.1 + 1e-5;
    for (t, s) in cumulative {
        y2 = advance(y2, s, t)?.end
    }
    Ok([max, (y2 - y) / 1e-5, affine.a, ab])
}
