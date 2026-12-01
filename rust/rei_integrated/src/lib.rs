#![forbid(unsafe_code)]
//! Independent AXBI characteristic research. The pinned local rei_microphysics
//! crate owns the physical source, atomic rates and EOS; no external runtime.
pub mod cohort;
pub mod diagnostics;
pub mod evolution;
pub mod moments;
pub mod transport;
pub const RESEARCH_SCOPE: &str = "AXBI independent invariant characteristic coordinate";
pub type Result<T> = std::result::Result<T, String>;
pub fn cv<T>(r: std::result::Result<T, rei_microphysics::ForwardError>) -> Result<T> {
    r.map_err(|e| e.to_string())
}
pub fn sum<I: IntoIterator<Item = f64>>(xs: I) -> f64 {
    let (mut s, mut c) = (0., 0.);
    for x in xs {
        let y = x - c;
        let t = s + y;
        c = (t - s) - y;
        s = t;
    }
    s
}
pub mod receiver_cells;
pub mod future;
pub mod atomic_feedback;
pub mod optical_screen;
