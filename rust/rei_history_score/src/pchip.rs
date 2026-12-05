//! Shape-preserving interpolation in the original two native clocks.
//! Derivatives follow the SciPy PchipInterpolator endpoint rule. The cursor
//! visits each requested coordinate once. Only local stencil slopes are needed.
fn slope(x: &[f64], y: &[f64], i: usize) -> f64 {
    (y[i + 1] - y[i]) / (x[i + 1] - x[i])
}

fn edge(h: f64, h1: f64, m: f64, m1: f64) -> f64 {
    let d = ((2.0 * h + h1) * m - h * m1) / (h + h1);
    if d.signum() != m.signum() || m == 0.0 {
        return 0.0;
    }
    if m.signum() != m1.signum() && d.abs() > 3.0 * m.abs() {
        3.0 * m
    } else {
        d
    }
}

fn derivative(x: &[f64], y: &[f64], i: usize) -> f64 {
    let n = x.len();
    if n == 2 {
        return slope(x, y, 0);
    }
    if i == 0 {
        return edge(x[1] - x[0], x[2] - x[1], slope(x, y, 0), slope(x, y, 1));
    }
    if i + 1 == n {
        return edge(
            x[n - 1] - x[n - 2],
            x[n - 2] - x[n - 3],
            slope(x, y, n - 2),
            slope(x, y, n - 3),
        );
    }
    let a = slope(x, y, i - 1);
    let b = slope(x, y, i);
    if a == 0.0 || b == 0.0 || a.signum() != b.signum() {
        return 0.0;
    }
    let left = x[i] - x[i - 1];
    let right = x[i + 1] - x[i];
    let w1 = 2.0 * right + left;
    let w2 = right + 2.0 * left;
    1.0 / ((w1 / a + w2 / b) / (w1 + w2))
}

pub fn cells(axis: &[f64], query: &[f64]) -> Result<Vec<usize>, String> {
    if axis.len() < 2
        || !axis.windows(2).all(|w| w[1] > w[0])
        || !query.windows(2).all(|w| w[1] > w[0])
        || query
            .iter()
            .any(|&q| !(axis[0]..=axis[axis.len() - 1]).contains(&q))
    {
        return Err("invalid clock, unbounded or unsorted query".into());
    }
    let mut i = 0;
    Ok(query
        .iter()
        .map(|&q| {
            while i + 2 < axis.len() && axis[i + 1] <= q {
                i += 1;
            }
            i
        })
        .collect())
}

pub fn sample(x: &[f64], y: &[f64], q: &[f64], idx: &[usize]) -> Result<Vec<f64>, &'static str> {
    q.iter()
        .zip(idx)
        .map(|(&at, &i)| {
            let dx = at - x[i];
            let h = x[i + 1] - x[i];
            let m = slope(x, y, i);
            let left = derivative(x, y, i);
            let right = derivative(x, y, i + 1);
            let t = (left + right - 2.0 * m) / h;
            let a = t / h;
            let b = (m - left) / h - t;
            let d2 = dx * dx;
            // Match ascending-power summation of scipy.interpolate.PPoly.
            let sample = ((y[i] + left * dx) + b * d2) + a * (d2 * dx);
            if sample.is_finite() {
                Ok(sample)
            } else {
                Err("nonfinite interpolated native field")
            }
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn finite_nodes_with_overflowing_interpolation_fail() {
        let axis = [0., 1., 2.];
        assert!(sample(&axis, &[1e308, -1e308, 1e308], &[0.5], &[0]).is_err());
    }
    #[test]
    fn linear_endpoint_plateau_and_turning_point() {
        let x = [0., 1., 2., 4.];
        let q = [0., 0.25, 1., 1.25, 4.];
        let i = cells(&x, &q).unwrap();
        assert_eq!(
            sample(&x, &[2., 5., 8., 14.], &q, &i).unwrap(),
            [2., 2.75, 5., 5.75, 14.]
        );
        let y = [0., 2., 2., 0.];
        assert_eq!(derivative(&x, &y, 1), 0.);
        assert_eq!(derivative(&x, &y, 2), 0.);
        assert_eq!(sample(&x, &y, &q, &i).unwrap()[3], 2.);
        assert!(cells(&x, &[-0.1]).is_err());
        assert!(cells(&x, &[1.0, 0.5]).is_err());
    }
}
