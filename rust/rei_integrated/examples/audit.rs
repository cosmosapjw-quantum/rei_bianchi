use rei_integrated::{
    diagnostics::*,
    transport::{Case, Model},
};
fn main() -> Result<(), String> {
    let m = Model::new(
        Case {
            shear: 0.01,
            same_h: false,
        },
        128,
        8,
        32,
    )?;
    for n in [32, 64, 128] {
        println!("RKTE_RECEIVER,{n},{:?}", receiver_witness(&m, n)?);
        println!("TILT,{n},{:?}", tilt_witness(0.05, n)?);
    }
    println!("MEMORY,{:?}", memory_witness(&m)?);
    if let Some(path) = std::env::args().nth(1) {
        let s = std::fs::read_to_string(path).map_err(|e| e.to_string())?;
        let rows: Vec<_> = s
            .lines()
            .skip(1)
            .map(|l| {
                l.split(',')
                    .map(|s| s.parse::<f64>().unwrap())
                    .collect::<Vec<_>>()
            })
            .collect();
        println!("a,time,ff_gross_ev_h_s,ff_abs_ev_h_s,ff_ratio512,rct_KF96_h_s,rct_GM25_h_s,bind_KF96_ev_h_s,bind_GM25_ev_h_s,charge_defect,energy_defect");
        let f = |x: Option<f64>| x.map(|v| format!("{v:.17e}")).unwrap_or("NA".into());
        let mut indices: Vec<_> = (0..rows.len()).step_by(8).collect();
        if indices.last() != Some(&(rows.len() - 1)) {
            indices.push(rows.len() - 1)
        }
        for i in indices {
            let v = &rows[i];
            let z = atomic_row(&m, v[0], [v[2], v[3], v[4]], v[6])?;
            println!(
                "{:.17e},{:.17e},{:.17e},{:.17e},{:.17e},{},{},{},{},{:.17e},{:.17e}",
                v[0],
                v[1],
                z.ff_gross,
                z.ff_abs,
                z.ff_ratio,
                f(z.rct[0]),
                f(z.rct[1]),
                f(z.rct_binding[0]),
                f(z.rct_binding[1]),
                z.charge_defect,
                z.energy_defect
            );
        }
    }
    Ok(())
}
