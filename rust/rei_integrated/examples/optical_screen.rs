use rei_integrated::{
    atomic_feedback::parse,
    optical_screen as o,
    transport::{Case, Model},
    Result,
};
fn main() -> Result<()> {
    let a: Vec<_> = std::env::args().collect();
    let m = Model::new(
        Case {
            shear: if a[1] == "PLUS" { 0.01 } else { 0. },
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
    let n = a[4].parse().unwrap();
    let out = std::io::BufWriter::new(std::io::stdout());
    match a[2].as_str() {
        "polarized" => o::polarized(&m, &h, n, a[5].parse().unwrap(), out),
        "visibility" => o::visibility(&m, &h, n, out),
        _ => Err("mode".into()),
    }
}
