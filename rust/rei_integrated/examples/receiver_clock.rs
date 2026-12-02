use rei_integrated::{
    receiver_cells::evolve_on_clock,
    transport::{Case, Model},
    Result,
};
fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: receiver_clock ZERO|PLUS NCELL CLOCK.txt".into());
    }
    let shear = match args[1].as_str() {
        "ZERO" => 0.,
        "PLUS" => 0.01,
        _ => return Err("unknown paired case".into()),
    };
    let ncell = args[2].parse().map_err(|_| "cell count")?;
    let clock = std::fs::read_to_string(&args[3])
        .map_err(|e| e.to_string())?
        .lines()
        .map(str::parse)
        .collect::<std::result::Result<_, _>>()
        .map_err(|_| "invalid scale factor")?;
    let model = Model::new(
        Case {
            shear,
            same_h: false,
        },
        32,
        8,
        32,
    )?;
    evolve_on_clock(
        &model,
        ncell,
        1,
        3,
        1,
        clock,
        &mut std::io::BufWriter::new(std::io::stdout()),
    )
}
