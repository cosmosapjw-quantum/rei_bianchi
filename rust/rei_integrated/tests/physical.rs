use rei_integrated::{
    cohort::{gauss2, Packet},
    diagnostics::*,
    moments::*,
    transport::*,
};
#[test]
fn affine_limits_and_ledgers() {
    for t in [0., 1e-16, 1e-8, 0.099999, 0.1, 1., 100., 1e5] {
        let r = advance(0.7, 0.3, t).unwrap();
        assert!(r.end >= 0. && r.removed >= 0. && r.first <= r.mean);
        assert!((r.end + r.removed - 1.).abs() < 1e-12);
    }
    let r = advance(0.7, 0.3, 0.).unwrap();
    assert!((r.mean - 0.85).abs() < 1e-15);
    assert!((r.first - 0.45).abs() < 1e-15);
    // Independent numerical midpoint integral of the exact population.
    let t = 2.4_f64;
    let r = advance(0.7, 0.3, t).unwrap();
    let (mut m, mut f) = (0., 0.);
    for i in 0..100000 {
        let s = (i as f64 + 0.5) / 100000.;
        let y = 0.7 * (-t * s).exp() + 0.3 * (-(-t * s).exp_m1()) / t;
        m += y / 100000.;
        f += s * y / 100000.;
    }
    assert!((r.mean - m).abs() < 1e-10 && (r.first - f).abs() < 1e-10);
}
#[test]
fn memory_initial_term_and_composition() {
    let mut y = 0.8;
    let mut a = Affine::identity();
    for i in 0..100 {
        let t = 0.002 * (1. + i as f64 / 100.);
        let s = 0.001 * (i + 1) as f64;
        let z = advance(y, s, t).unwrap();
        a = Affine {
            a: z.survival,
            b: s * z.source_survival,
        }
        .after(a);
        y = z.end;
    }
    assert!((a.apply(0.8) - y).abs() < 1e-14);
    assert!(a.apply(0.8) - a.apply(0.) > 0.1);
}
#[test]
fn gaussian_positive_four_moments() {
    let x: Vec<_> = (0..9)
        .map(|i| Packet {
            ray: 0,
            q: 20. + i as f64 * 0.1,
            n: 1. / (i + 1) as f64,
        })
        .collect();
    let g = gauss2(&x).unwrap();
    assert!(g.iter().all(|p| p.n > 0. && p.q >= x[0].q && p.q <= x[8].q));
    for k in 0..4 {
        let v = |p: &Packet| p.n * (p.q - 20.).powi(k);
        let a = x.iter().map(v).sum::<f64>();
        let b = g.iter().map(v).sum::<f64>();
        assert!((a - b).abs() < 1e-11);
    }
}
#[test]
fn source_and_single_step_conservation() {
    let m = Model::new(
        Case {
            shear: 0.01,
            same_h: false,
        },
        256,
        8,
        32,
    )
    .unwrap();
    let s = m.initial_state().unwrap();
    let p = m.next(s.p, s.p.a * 1.0001).unwrap();
    let mid = m.next(s.p, (s.p.a * p.a).sqrt()).unwrap();
    let slab = Slab::new(&m, s.p, p, mid).unwrap();
    assert!(slab.source_n > 0. && slab.source_moment_error < 1e-12);
    let r = m.step(&s, p.a, 1).unwrap();
    assert!(r.local_n.abs() < 1e-10 && r.local_u.abs() < 1e-9 && r.memory_err < 1e-12);
    assert!(r.state.n.iter().all(|v| *v >= 0.));
}
#[test]
fn finite_shear_nonidentifiability() {
    let m = Model::new(
        Case {
            shear: 0.01,
            same_h: false,
        },
        128,
        8,
        32,
    )
    .unwrap();
    let a = receiver_witness(&m, 64).unwrap();
    let b = receiver_witness(&m, 128).unwrap();
    assert!(a[0].abs() < 1e-14 && a[1].abs() < 1e-14);
    assert!((a[4] - a[5]).abs() > 1e-20);
    assert!((a[4] - b[4]).abs() < 1e-30);
    assert!(tilt_witness(0.05, 64).unwrap()[3] < 1e-14);
}
#[test]
fn atomic_source_ownership() {
    let m = Model::new(
        Case {
            shear: 0.,
            same_h: false,
        },
        128,
        8,
        32,
    )
    .unwrap();
    let r = atomic_row(&m, 0.1, [0.3, 0.4, 0.01], 8000.).unwrap();
    assert!((r.rct[1].unwrap() / r.rct[0].unwrap() - 17.).abs() < 1e-12);
    assert!(r.charge_defect < 1e-14 && r.energy_defect < 1e-14 && r.ff_abs >= 0.);
}
