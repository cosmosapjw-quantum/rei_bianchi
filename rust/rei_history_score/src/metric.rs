use serde_json::{json, Value};

#[derive(Clone, Copy, Debug, Default)]
pub struct Stat {
    active: usize,
    miss: usize,
    rel: f64,
    abs: f64,
    inactive: f64,
}
impl Stat {
    fn add(&mut self, err: f64, den: f64, floor: f64) {
        self.abs = self.abs.max(err);
        if den >= floor {
            self.active += 1;
            self.miss += usize::from(err >= 0.1 * den);
            self.rel = self.rel.max(err / den);
        } else {
            self.inactive = self.inactive.max(err / floor);
        }
    }
}

/// Packed absolute errors and reference magnitudes, followed by the exact
/// scalar reduction order. No FMA, reassociation or fast-math is required.
#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx")]
unsafe fn packed(lo: &[f64], hi: &[f64], floor: f64, s: &mut Stat) -> usize {
    use std::arch::x86_64::*;
    let stop = lo.len() / 4 * 4;
    let sign = _mm256_set1_pd(-0.0);
    let mut err = [0.; 4];
    let mut den = [0.; 4];
    for i in (0..stop).step_by(4) {
        let a = _mm256_loadu_pd(lo.as_ptr().add(i));
        let b = _mm256_loadu_pd(hi.as_ptr().add(i));
        _mm256_storeu_pd(
            err.as_mut_ptr(),
            _mm256_andnot_pd(sign, _mm256_sub_pd(b, a)),
        );
        _mm256_storeu_pd(den.as_mut_ptr(), _mm256_andnot_pd(sign, b));
        for j in 0..4 {
            s.add(err[j], den[j], floor);
        }
    }
    stop
}

pub fn avx_available() -> bool {
    #[cfg(target_arch = "x86_64")]
    {
        std::is_x86_feature_detected!("avx")
    }
    #[cfg(not(target_arch = "x86_64"))]
    {
        false
    }
}

pub fn agreement(
    old: &[f64],
    new: &[f64],
    floor: &[f64; 7],
    lanes: bool,
) -> Result<Value, &'static str> {
    if old.iter().chain(new).any(|v| !v.is_finite()) {
        return Err("nonfinite comparison input");
    }
    let n = old.len() / 7;
    let mut stats = [Stat::default(); 7];
    for f in 0..7 {
        let lo = &old[f * n..(f + 1) * n];
        let hi = &new[f * n..(f + 1) * n];
        #[cfg(target_arch = "x86_64")]
        let start = if lanes && avx_available() {
            unsafe { packed(lo, hi, floor[f], &mut stats[f]) }
        } else {
            0
        };
        #[cfg(not(target_arch = "x86_64"))]
        let start = {
            let _ = lanes;
            0
        };
        for i in start..n {
            stats[f].add((hi[i] - lo[i]).abs(), hi[i].abs(), floor[f]);
        }
    }
    if stats
        .iter()
        .any(|s| !s.abs.is_finite() || !s.rel.is_finite() || !s.inactive.is_finite())
    {
        return Err("nonfinite absolute or scaled discretization error");
    }
    let map = |values: [f64; 7]| {
        super::FIELDS
            .iter()
            .zip(values)
            .map(|(k, v)| (k.to_string(), json!(v)))
            .collect::<serde_json::Map<_, _>>()
    };
    let counts = |values: [usize; 7]| {
        super::FIELDS
            .iter()
            .zip(values)
            .map(|(k, v)| (k.to_string(), json!(v)))
            .collect::<serde_json::Map<_, _>>()
    };
    Ok(
        json!({"active":stats.iter().map(|s|s.active).sum::<usize>(),"miss":stats.iter().map(|s|s.miss).sum::<usize>(),
      "max_relative_active":stats.iter().map(|s|s.rel).fold(0.,f64::max),
      "max_inactive_floor_units":stats.iter().map(|s|s.inactive).fold(0.,f64::max),
      "field_max_abs":map(stats.map(|s|s.abs)), "field_max_relative_active":map(stats.map(|s|s.rel)),
      "field_active":counts(stats.map(|s|s.active)), "field_misses":counts(stats.map(|s|s.miss))}),
    )
}
#[cfg(test)]
mod tests {
    #[test]
    fn reject_overflow_in_error_and_normalization_in_both_kernels() {
        for lanes in [false, true] {
            let a = [-1e308; 35];
            assert!(super::agreement(&a, &[1e308; 35], &[1.; 7], lanes).is_err());
            assert!(super::agreement(&a, &[1e-200; 35], &[1e-250; 7], lanes).is_err());
            assert!(super::agreement(&a, &[0.; 35], &[1e-250; 7], lanes).is_err());
        }
    }
    #[test]
    fn exact_floor_and_strict_tenth() {
        let mut a = [0.; 35];
        let mut b = [0.; 35];
        a[0] = 9.;
        b[0] = 10.;
        a[4] = 1.;
        b[4] = 1.;
        let scalar = super::agreement(&a, &b, &[1.; 7], false).unwrap();
        assert_eq!(scalar["active"], 2);
        assert_eq!(scalar["miss"], 1);
        assert_eq!(scalar, super::agreement(&a, &b, &[1.; 7], true).unwrap());
    }
}
