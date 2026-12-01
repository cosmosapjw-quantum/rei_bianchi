use rei_integrated::{future, Result};
fn main() -> Result<()> {
    let a: Vec<_> = std::env::args().collect();
    let plus = a.get(1).map(|x| x == "PLUS").unwrap_or(false);
    if a.get(2).map(|x| x == "adjoint").unwrap_or(false) {
        println!("{:?}", future::adjoint(plus)?);
        return Ok(());
    }
    if a.get(2).map(|v| v == "full").unwrap_or(false) {
        let h = std::fs::read_to_string(&a[7]).map_err(|e| e.to_string())?;
        return future::run_full(
            plus,
            a[3].parse().unwrap(),
            a[4].parse().unwrap(),
            a[5].parse().unwrap(),
            a[6].parse().unwrap(),
            &h,
            std::io::BufWriter::new(std::io::stdout()),
        );
    }
    if a.get(2).map(|v| v == "ff").unwrap_or(false) {
        return future::run_ff(
            plus,
            a[3].parse().unwrap(),
            a[4].parse().unwrap(),
            a[5].parse().unwrap(),
            std::io::BufWriter::new(std::io::stdout()),
        );
    }
    if a.get(2).map(|v| v == "ground").unwrap_or(false) {
        return future::run_ground(
            plus,
            a[3].parse().unwrap(),
            a[4].parse().unwrap(),
            a[5].parse().unwrap(),
            std::io::BufWriter::new(std::io::stdout()),
        );
    }
    if a.get(2).map(|v| v == "combined").unwrap_or(false) {
        return future::run_ground_ff(
            plus,
            a[3].parse().unwrap(),
            a[4].parse().unwrap(),
            a[5].parse().unwrap(),
            a[6].parse().unwrap(),
            a[7].parse().unwrap(),
            std::io::BufWriter::new(std::io::stdout()),
        );
    }
    future::run(
        plus,
        a[2].parse().unwrap(),
        a[3].parse().unwrap(),
        a[4].parse().unwrap(),
        a[5].parse().unwrap(),
        std::io::BufWriter::new(std::io::stdout()),
    )
}
