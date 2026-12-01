use rei_integrated::{
    atomic_feedback as a,
    transport::{Case, Model},
    Result,
};
fn main() -> Result<()> {
    let x: Vec<_> = std::env::args().collect();
    let m = Model::new(
        Case {
            shear: if x[1] == "PLUS" { 0.01 } else { 0. },
            same_h: false,
        },
        32,
        8,
        32,
    )?;
    let h = a::parse(
        &m,
        &std::fs::read_to_string(&x[3]).map_err(|e| e.to_string())?,
    )?;
    match x[2].as_str() {
        "audit" => a::audit(
            &m,
            &h,
            x[4].parse().unwrap(),
            x[5].parse().unwrap(),
            std::io::BufWriter::new(std::io::stdout()),
        ),
        "tracer" => a::tracer(
            &m,
            &h,
            x[4].parse().unwrap(),
            x[5].parse().unwrap(),
            std::io::BufWriter::new(std::io::stdout()),
        ),
        "rct" => {
            println!("{:?}", a::rct(&m, &h)?);
            Ok(())
        }
        _ => Err("mode".into()),
    }
}
