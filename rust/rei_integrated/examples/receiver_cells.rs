use rei_integrated::{
    receiver_cells::run_mode,
    transport::{Case, Model},
    Result,
};
fn main() -> Result<()> {
    let a: Vec<_> = std::env::args().collect();
    if a.len() != 7 && a.len() != 8 {
        return Err("usage receiver_cells CASE NCELL STEPS NSLAB ORDER NMU [MODE]".into());
    }
    let (shear, same_h) = match a[1].as_str() {
        "ZERO" => (0., false),
        "PLUS" => (0.01, false),
        "MINUS" => (-0.01, false),
        "HALF" => (0.005, false),
        "SAMEH" => (0.01, true),
        _ => return Err("case".into()),
    };
    let n: Vec<usize> = a[2..].iter().map(|x| x.parse().unwrap()).collect();
    let m = Model::new(Case { shear, same_h }, 32, n[4], 32)?;
    run_mode(
        &m,
        n[0],
        n[1],
        n[2],
        n[3],
        *n.get(5).unwrap_or(&0),
        &mut std::io::BufWriter::new(std::io::stdout()),
    )
}
