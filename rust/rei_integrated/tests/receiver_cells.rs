use rei_integrated::{
    receiver_cells::*,
    transport::{Case, Model, A0},
};
#[test]
fn positive_moment_projection() {
    let q = [0.02, 0.11, 0.36, 0.58, 0.87, 0.98];
    let w = [0.08, 0.15, 0.22, 0.22, 0.22, 0.11];
    for mean in [0.03, 0.2, 0.5, 0.8, 0.97] {
        let p = project_mass(&q, &w, 0.7, mean).unwrap();
        assert!(p.iter().all(|&x| x >= 0.));
        assert!((p.iter().sum::<f64>() - 0.7).abs() < 2e-13);
        assert!((p.iter().zip(q).map(|(p, q)| p * q).sum::<f64>() - 0.7 * mean).abs() < 2e-13);
    }
}
#[test]
fn actual_source_and_stock_ledger() {
    let m = Model::new(
        Case {
            shear: 0.01,
            same_h: false,
        },
        32,
        8,
        32,
    )
    .unwrap();
    let mut st = CellState::new(&m, 64).unwrap();
    for i in 1..=8 {
        let a = A0 * (0.001 * i as f64).exp();
        let r = st.advance(&m, a, 2, 3).unwrap();
        assert!(r.local_n.abs() < 1e-10 && r.local_u.abs() < 1e-9);
    }
    assert!(st.stock.iter().all(|s| s.n >= 0.));
}

#[test]
fn actual_frozen_history_reverse() {
    for plus in [false, true] {
        let r = rei_integrated::future::adjoint(plus).unwrap();
        assert_eq!(r[1], 128.);
        assert!(r[3] < 1e-11 && r[4] < 1e-11);
        assert!((r[5] - r[6]).abs() < 1e-13);
        assert!((r[7] - 1.).abs() > 0.01); // signed cross terms actually matter
    }
}
#[test]
fn spontaneous_ground_moments() {
    use rei_integrated::atomic_feedback::ground;
    use rei_microphysics::{axbi_rates::AxbiProvider, HHeModel};
    let c = HHeModel::controlled_fixture();
    for t in [8.1, 1000., 10000., 20000.] {
        let p = AxbiProvider.rates(t).unwrap();
        for k in 0..3 {
            let a = ground(k, t, 32).unwrap();
            let b = ground(k, t, 64).unwrap();
            assert!((a.a / b.a - 1.).abs() < 1e-8);
            assert!(
                (b.photon_ev - c.threshold_ev[k] * b.a - b.kinetic_ev).abs() < 2e-14 * b.photon_ev
            );
            assert!(b.a <= p.rr_cm3_s[k] && b.kinetic_ev * c.ev_erg <= p.rr_cooling_erg_cm3_s[k]);
        }
    }
}
#[test]
fn matched_seed_future_compression() {
    use rei_integrated::future;
    let mut a = Vec::new();
    let mut b = Vec::new();
    future::run(false, 8, 2, 0, 1e-8, &mut a).unwrap();
    future::run(false, 8, 2, 2, 1e-8, &mut b).unwrap();
    let last = |v: Vec<u8>| {
        String::from_utf8(v)
            .unwrap()
            .lines()
            .last()
            .unwrap()
            .split(',')
            .map(|x| x.parse::<f64>().unwrap())
            .collect::<Vec<_>>()
    };
    let a = last(a);
    let b = last(b);
    assert!(b[12] < a[12] && (b[6] - a[6]).abs() < 1e-4);
    assert!(b[15] <= 1e-8);
}

#[test]
fn combined_continuum_ff_live_ledger() {
    use rei_integrated::future;
    let mut b = Vec::new();
    future::run_ground_ff(false, 8, 2, 16, 256, 65536., &mut b).unwrap();
    let t = String::from_utf8(b).unwrap();
    let mut rows = t.lines();
    let cols: Vec<_> = rows.next().unwrap().split(',').collect();
    let vals: Vec<f64> = rows
        .last()
        .unwrap()
        .split(',')
        .map(|x| x.parse().unwrap())
        .collect();
    let v = |k: &str| vals[cols.iter().position(|x| *x == k).unwrap()];
    assert!(v("internalU") > 0. && v("ffStock") > 0. && v("ffNet") > 0.);
    assert!(
        v("Nres").abs() < 1e-10
            && v("Ures").abs() < 1e-9
            && v("photUres").abs() < 1e-10
            && v("ffRes").abs() < 1e-10
    );
    assert!((v("ffEmit") / v("ffGross") - 1.).abs() < 1e-4);
}
#[test]
fn isotropic_screen_is_exact_control() {
    use rei_integrated::{
        atomic_feedback::Hist,
        optical_screen,
        transport::{Case, Model, A0},
    };
    let m = Model::new(
        Case {
            shear: 0.,
            same_h: false,
        },
        32,
        8,
        32,
    )
    .unwrap();
    let mut p = m.initial().unwrap();
    let mut h = vec![Hist {
        p,
        x: [0.7, 0.5, 0.],
        t: 10000.,
    }];
    for i in 1..=16 {
        p = m.next(p, A0 * (1. + i as f64 * 0.001)).unwrap();
        h.push(Hist {
            p,
            x: [0.7, 0.5, 0.],
            t: 10000.,
        });
    }
    let mut b = Vec::new();
    optical_screen::polarized(&m, &h, 32, 1, &mut b).unwrap();
    let t = String::from_utf8(b).unwrap();
    let v: Vec<f64> = t
        .lines()
        .last()
        .unwrap()
        .split(',')
        .map(|s| s.parse().unwrap())
        .collect();
    assert!((v[3] - 1.).abs() < 1e-12 && v[4].abs() < 1e-12 && v[7].abs() < 1e-12);
    assert!(v[10] < 1e-12 && v[12] > 0.);
}
