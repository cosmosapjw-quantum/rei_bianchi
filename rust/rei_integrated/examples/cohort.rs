use rei_integrated::transport::{Case, Model};
fn main() -> Result<(), String> {
    let a: Vec<_> = std::env::args().collect();
    if a.len() != 8 {
        return Err("usage cohort CASE BINS NMU NS STEPS NSLAB TOL".into());
    }
    let case = match a[1].as_str() {
        "ZERO" => Case {
            shear: 0.,
            same_h: false,
        },
        "PLUS" => Case {
            shear: 0.01,
            same_h: false,
        },
        "MINUS" => Case {
            shear: -0.01,
            same_h: false,
        },
        "HALF" => Case {
            shear: 0.005,
            same_h: false,
        },
        "SAMEH" => Case {
            shear: 0.01,
            same_h: true,
        },
        _ => return Err("case".into()),
    };
    let n: Vec<usize> = a[2..7].iter().map(|v| v.parse().unwrap()).collect();
    let tol: f64 = a[7].parse().unwrap();
    let m = Model::new(case, 32, n[1], n[2])?;
    m.run_cohort(
        n[3],
        n[4],
        n[0],
        tol,
        &mut std::io::BufWriter::new(std::io::stdout()),
    )
}
