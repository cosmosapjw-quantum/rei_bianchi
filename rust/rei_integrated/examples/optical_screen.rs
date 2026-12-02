use rei_integrated::{
    atomic_feedback::parse,
    optical_screen as o,
    transport::{Case, Model},
    Result,
};
fn arg<T: std::str::FromStr>(a: &[String], i: usize, name: &str) -> Result<T> {
    a.get(i)
        .ok_or_else(|| format!("missing {name}"))?
        .parse()
        .map_err(|_| format!("invalid {name}"))
}
fn main() -> Result<()> {
    let a: Vec<_> = std::env::args().collect();
    if a.len() < 5 {
        return Err("usage: optical_screen ZERO|PLUS visibility|polarized|paired HISTORY N_MU [STRIDE [FACTOR [SUBSTEPS [ATOL]]]]".into());
    }
    let shear = match a[1].as_str() {
        "PLUS" => 0.01,
        "ZERO" => 0.,
        _ => return Err("case must be ZERO or PLUS".into()),
    };
    let m = Model::new(
        Case {
            shear,
            same_h: false,
        },
        32,
        8,
        32,
    )?;
    let h = parse(
        &m,
        &std::fs::read_to_string(&a[3]).map_err(|e| e.to_string())?,
    )?;
    let n = arg(&a, 4, "nmu")?;
    let out = std::io::BufWriter::new(std::io::stdout());
    match a[2].as_str() {
        "polarized" => o::polarized(&m, &h, n, arg(&a, 5, "stride")?, out),
        "visibility" => o::visibility(&m, &h, n, out),
        "paired" => o::paired(
            &m,
            &h,
            o::PairedOptions {
                nmu: n,
                output_stride: arg(&a, 5, "stride")?,
                shear_factor: arg(&a, 6, "factor")?,
                substeps: if a.len() > 7 {
                    arg(&a, 7, "substeps")?
                } else {
                    1
                },
                atol: if a.len() > 8 {
                    arg(&a, 8, "atol")?
                } else {
                    1e-11
                },
            },
            out,
        ),
        _ => Err("mode".into()),
    }
}
