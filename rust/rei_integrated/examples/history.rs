use rei_integrated::transport::{Case, Model};
fn main() -> Result<(), String> {
    let a: Vec<_> = std::env::args().collect();
    if !(7..=8).contains(&a.len()) {
        return Err("usage history CASE NQ NMU NS STEPS NSLAB [SOURCE_MODE]".into());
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
    let n: Vec<usize> = a[2..7].iter().map(|x| x.parse().unwrap()).collect();
    let mut m = Model::new(case, n[0], n[1], n[2])?;
    m.source_mode = a.get(7).map(|x| x.parse().unwrap()).unwrap_or(1);
    if m.source_mode > 2 {
        return Err("source mode".into());
    }
    eprintln!(
        "case={} q={} angular={} source_cells={} nh0={:.17e} class_mom={:?}",
        a[1], n[0], n[1], n[2], m.nh0, m.source_mom
    );
    m.run(n[3], n[4], &mut std::io::BufWriter::new(std::io::stdout()))
}
