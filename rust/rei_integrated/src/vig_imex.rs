//! VigilODE MIT-licensed numerical kernels, revision 27840896398b03efe64ba6f3da196741b3421047

//! Error signature adapted to the REI crate. Both LU bodies use dense extents in this adapter.

pub fn scaled_error_component(error: f64, scale: f64) -> f64 {
    if scale == 0.0 {
        if error == 0.0 { 0.0 } else { f64::INFINITY }
    } else {
        error / scale
    }
}

fn lu_in_place(
    a: &mut [f64],
    n: usize,
    pivots: &mut [usize],
    row_end: &mut [usize],
    l_start: &mut [usize],
) -> crate::Result<()> {
    for k in 0..n {
        let mut p = k;
        let mut max = a[k * n + k].abs();
        for i in k + 1..n {
            let v = a[i * n + k].abs();
            if v > max {
                max = v;
                p = i;
            }
        }
        if !(max > 0.0 && max.is_finite()) {
            return Err(format!(
                "RODAS5P fast LU: singular or non-finite pivot at column {k}"
            ));
        }
        pivots[k] = p;
        if p != k {
            // Both rows are zero beyond their ends; the pivot row reaches
            // column k, so this span covers their multipliers as well.
            let span = row_end[k].max(row_end[p]) + 1;
            for j in 0..span {
                a.swap(k * n + j, p * n + j);
            }
            row_end.swap(k, p);
            l_start.swap(k, p);
        }
        let pivot_end = row_end[k];
        let (top, bottom) = a.split_at_mut((k + 1) * n);
        let pivot_row = &top[k * n + k..k * n + pivot_end + 1];
        let pivot = pivot_row[0];
        for (offset, row) in bottom.chunks_exact_mut(n).enumerate() {
            if row[k] == 0.0 {
                continue;
            }
            let i = k + 1 + offset;
            let l = row[k] / pivot;
            row[k] = l;
            l_start[i] = l_start[i].min(k);
            for (x, r) in row[k + 1..=pivot_end].iter_mut().zip(&pivot_row[1..]) {
                *x -= l * r;
            }
            row_end[i] = row_end[i].max(pivot_end);
        }
    }
    Ok(())
}

fn lu_solve_in_place(
    lu: &[f64],
    n: usize,
    pivots: &[usize],
    row_end: &[usize],
    l_start: &[usize],
    b: &mut [f64],
) {
    for (k, &p) in pivots.iter().enumerate().take(n) {
        b.swap(k, p);
    }
    for i in 0..n {
        let start = l_start[i].min(i);
        let row = &lu[i * n + start..i * n + i];
        let mut sum = b[i];
        for (l, x) in row.iter().zip(&b[start..i]) {
            sum -= l * x;
        }
        b[i] = sum;
    }
    for i in (0..n).rev() {
        let end = row_end[i];
        let row = &lu[i * n + i..i * n + end + 1];
        let mut sum = b[i];
        for (u, x) in row[1..].iter().zip(&b[i + 1..=end]) {
            sum -= u * x;
        }
        b[i] = sum / row[0];
    }
}


pub fn solve4(a: [[f64; 4]; 4], mut b: [f64; 4]) -> crate::Result<[f64; 4]> {
    let mut matrix: [f64; 16] = std::array::from_fn(|i| a[i / 4][i % 4]);
    let mut pivots = [0; 4];
    let mut row_end = [3; 4];
    let mut l_start = [0; 4];
    lu_in_place(&mut matrix, 4, &mut pivots, &mut row_end, &mut l_start)?;
    lu_solve_in_place(&matrix, 4, &pivots, &row_end, &l_start, &mut b);
    Ok(b)
}

/// A conservative local guard for the explicit Compton contribution only.
/// The coupled gas and radiation retain their native implicit equations.
#[cfg(feature = "vig-auto")]
pub fn eligible_compton_split(dt: f64, previous_dt: f64, slope: f64) -> bool {
    dt.is_finite() && dt > 0. && slope.is_finite() && dt*slope.abs() <= 0.5
        && (previous_dt == 0. || (previous_dt > 0. && dt <= 2.*previous_dt))
}

#[cfg(feature = "vig-auto")]
pub fn within_compton_defect(defect_ev: f64, before_ev: f64, after_ev: f64) -> bool {
    let scale = before_ev.abs().max(after_ev.abs()).max(1e-6);
    defect_ev.is_finite() && defect_ev.abs() <= 1e-8 * scale
}
