"""Add the opt-in coupled IMEX experiment to a clean REI tree, using pinned VigilODE kernels."""
import argparse
from pathlib import Path
import re
import subprocess

VIGIL = "27840896398b03efe64ba6f3da196741b3421047"
REI = "50fa4aeeb506692ce072573abf54fd3b28141fc1"


def show(repo, commit, file):
    return subprocess.check_output(["git", "-C", repo, "show", f"{commit}:{file}"], text=True)


def function(src, name):
    return re.search(rf"^(?:pub )?fn {name}\(.*?^\}}", src, flags=re.M | re.S).group()


def replace(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"unexpected source at {old!r}")
    return src.replace(old, new)


def build(tree, vigil, rei):
    crate = tree / "rust/rei_integrated"
    base = show(rei, REI, "rust/rei_integrated/src/evolution.rs")
    path = crate / "src/evolution.rs"
    if path.read_text() != base:
        raise ValueError("Expected clean conservative producer evolution source at " + REI)
    vfast = show(vigil, VIGIL, "crates/rodas5p-integrators/src/rodas5p_fast.rs")
    norms = show(vigil, VIGIL, "crates/rodas5p-core/src/norms.rs")
    kernels = ["//! VigilODE MIT-licensed numerical kernels, revision " + VIGIL,
               "//! Error signature adapted to the REI crate. Both LU bodies use dense extents in this adapter.",
               function(norms, "scaled_error_component")]
    lu = function(vfast, "lu_in_place").replace(") -> CoreResult<()>", ") -> crate::Result<()>")
    lu = lu.replace("return Err(CoreError::LinearSolve(format!(", "return Err(format!(").replace('            )));','            ));')
    kernels += [lu, function(vfast, "lu_solve_in_place"), """
pub fn solve4(a: [[f64; 4]; 4], mut b: [f64; 4]) -> crate::Result<[f64; 4]> {
    let mut matrix: [f64; 16] = std::array::from_fn(|i| a[i / 4][i % 4]);
    let mut pivots = [0; 4];
    let mut row_end = [3; 4];
    let mut l_start = [0; 4];
    lu_in_place(&mut matrix, 4, &mut pivots, &mut row_end, &mut l_start)?;
    lu_solve_in_place(&matrix, 4, &pivots, &row_end, &l_start, &mut b);
    Ok(b)
}"""]
    (crate / "src/vig_imex.rs").write_text("\n\n".join(kernels) + "\n")
    (crate / "src/VIGILODE_LICENSE").write_text(show(vigil, VIGIL, "LICENSE"))
    src = replace(base, "use std::io::Write;", """use std::io::Write;
#[cfg(feature = "vig-imex")]
#[path = "vig_imex.rs"]
mod vig_imex;""")
    src = replace(src, "    pub new_abs: f64,", """    pub new_abs: f64,
    #[cfg(feature = "vig-imex")]
    pub previous_compton_erg_per_h_s: f64,
    #[cfg(feature = "vig-imex")]
    pub previous_interval_s: f64,""")
    src = replace(src, "fn solve4(mut a:", """#[cfg(feature = "vig-imex")]
use vig_imex::solve4;
#[cfg(not(feature = "vig-imex"))]
fn solve4(mut a:""")
    src = replace(src, "    r[0].abs()", """    let scale = x0[3].abs().max(x[3].abs()).max(1e-6);
    #[cfg(feature = "vig-imex")]
    let ew = vig_imex::scaled_error_component(r[3], scale).abs();
    #[cfg(not(feature = "vig-imex"))]
    let ew = r[3].abs() / scale;
    r[0].abs()""")
    src = replace(src, ".max(r[3].abs() / x0[3].abs().max(x[3].abs()).max(1e-6))", ".max(ew)")
    src = replace(src, "        let mut rhs_count = 0usize;", """        // Variable-step explicit AB2 at the midpoint, in the Lagrangian energy
        // coordinate w per H. Forward Euler starts the two-step method.
        // With spectral free-free enabled keep the existing native split.
        #[cfg(feature = "vig-imex")]
        let compton = if ff_snapshot.is_none() {
            let nold = self.nh0 / old.p.a.powi(3);
            let old_rhs = cv(AxbiProvider.point(&old.gas, nold, FHE*nold, 0.,
                                               2.7255/old.p.a, Default::default()))?.rhs;
            let start = old_rhs.cmb_to_gas_erg_cm3_s / nold;
            let midrate = if old.l.previous_interval_s > 0. {
                start + 0.5 * dt / old.l.previous_interval_s
                      * (start - old.l.previous_compton_erg_per_h_s)
            } else { start };
            Some((start, midrate))
        } else { None };
        let mut rhs_count = 0usize;""")
    src = replace(src, "            let mut spec = None;", """            #[cfg(feature = "vig-imex")]
            if let Some((_, extrapolated)) = compton {
                let rate = extrapolated * nh;
                let change = rate - p.cmb_to_gas_erg_cm3_s;
                let eos = cv(mg.eos(nh, FHE * nh))?;
                p.cmb_to_gas_erg_cm3_s = rate;
                p.thermal_micro_erg_cm3_s += change;
                p.w_dt_erg_per_h_s += change / nh;
                p.temperature_dt_k_s += 2. * change / (3. * c.kb_erg_k
                                          * (nh + FHE * nh + eos.electron_density_cm3));
            }
            let mut spec = None;""")
    src = replace(src, "        let mut l = old.l;", """        let mut l = old.l;
        #[cfg(feature = "vig-imex")]
        if let Some((rate, _)) = compton {
            l.previous_compton_erg_per_h_s = rate;
            l.previous_interval_s = dt;
        }""")
    path.write_text(src)
    # An archived state has no multistep history; start it with one Euler sample.
    future = crate / "src/future.rs"
    future.write_text(replace(future.read_text(), '        new_abs: scalar(s, "new_abs")?,',
                              '        new_abs: scalar(s, "new_abs")?,\n'
                              '        #[cfg(feature = "vig-imex")]\n        previous_interval_s: 0.,\n'
                              '        #[cfg(feature = "vig-imex")]\n        previous_compton_erg_per_h_s: 0.,'))
    manifest = crate / "Cargo.toml"
    manifest.write_text(replace(manifest.read_text(), "[workspace]", "[features]\nvig-imex = []\n\n[workspace]"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("tree", "vigilode", "rei_git"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    build(args.tree, args.vigilode, args.rei_git)
