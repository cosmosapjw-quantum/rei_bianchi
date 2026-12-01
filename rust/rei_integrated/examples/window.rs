use rei_integrated::{
    cohort::run_matched_window_with,
    transport::{Case, Model},
    Result,
};
fn main() -> Result<()> {
    let a: Vec<_> = std::env::args().collect();
    let m = Model::new(
        Case {
            shear: if a[1] == "ZERO" {
                0.
            } else if a[1] == "PLUS" {
                0.01
            } else {
                return Err("case".into());
            },
            same_h: false,
        },
        32,
        8,
        32,
    )?;
    run_matched_window_with(
        &m,
        0.16094371180792133,
        0.1615887759232985,
        std::path::Path::new(&a[2]),
        a.get(3).is_some_and(|v| v == "fine"),
    )
}
