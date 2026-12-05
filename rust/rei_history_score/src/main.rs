mod metric;
mod pchip;
use csv::StringRecord;
use flate2::read::GzDecoder;
use rayon::prelude::*;
use serde::Deserialize;
use serde_json::{json, Value};
use std::{
    collections::BTreeMap,
    env,
    fs::File,
    io::{BufReader, Read},
    path::{Path, PathBuf},
};

const FIELDS: [&str; 7] = [
    "x_HII",
    "x_HI",
    "x_HeI",
    "x_HeII",
    "x_HeIII",
    "xe_per_H",
    "temperature_K",
];
const CLOCKS: [&str; 2] = ["fixed_a", "fixed_t"];
type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[derive(Deserialize)]
struct Job {
    queries: PathBuf,
    floor_source: PathBuf,
    histories: BTreeMap<String, HistorySpec>,
    comparisons: BTreeMap<String, Comparison>,
    #[serde(default)]
    exports: BTreeMap<String, Vec<String>>,
}
#[derive(Deserialize)]
struct HistorySpec {
    path: PathBuf,
    steps: usize,
    #[serde(default)]
    permit_point_carriers: bool,
    #[serde(default)]
    ax12: Option<Variant>,
}
#[derive(Deserialize)]
struct Variant {
    initial_temperature: f64,
    source_factor: f64,
    source_baseline: String,
}
#[derive(Deserialize)]
struct Comparison {
    low: Vec<String>,
    high: Vec<String>,
}
struct History {
    samples: [Vec<f64>; 2],
    source: Vec<f64>,
    check: Value,
}

fn reader(path: &Path) -> Result<Box<dyn Read>> {
    let f = BufReader::new(File::open(path)?);
    if path.extension().is_some_and(|e| e == "gz") {
        Ok(Box::new(GzDecoder::new(f)))
    } else {
        Ok(Box::new(f))
    }
}
fn columns<const N: usize>(head: &StringRecord, names: [&str; N]) -> Result<[usize; N]> {
    let mut idx = [0; N];
    for (i, s) in names.iter().enumerate() {
        idx[i] = head
            .iter()
            .position(|c| c == *s)
            .ok_or_else(|| format!("missing {s}"))?;
    }
    Ok(idx)
}
fn queries(path: &Path) -> Result<[Vec<f64>; 2]> {
    let mut csv = csv::Reader::from_reader(reader(path)?);
    let cols = columns(csv.headers()?, ["a", "time_s"])?;
    let mut out = [vec![], vec![]];
    for line in csv.records() {
        let r = line?;
        for i in 0..2 {
            out[i].push(r[cols[i]].parse()?);
        }
    }
    if out[0].len() != 611 {
        return Err("expected original 611 queries".into());
    }
    Ok(out)
}
fn floors(path: &Path) -> Result<[[f64; 7]; 2]> {
    let value: Value = serde_json::from_reader(reader(path)?)?;
    let mut out = [[0.; 7]; 2];
    for (c, clock) in CLOCKS.iter().enumerate() {
        for (f, field) in FIELDS.iter().enumerate() {
            let v = value["rows"][clock]["observables"][field]["floor"]
                .as_f64()
                .ok_or("missing floor")?;
            if !v.is_finite() || v <= 0. {
                return Err("bad floor".into());
            }
            out[c][f] = v;
        }
    }
    Ok(out)
}
fn history(spec: &HistorySpec, query: &[Vec<f64>; 2]) -> Result<History> {
    let mut csv = csv::Reader::from_reader(reader(&spec.path)?);
    let cols = columns(
        csv.headers()?,
        [
            "a", "time_s", "xHII", "xHeII", "xHeIII", "xe", "T", "sourceN", "sourceU", "Nres",
            "Ures", "photUres", "maxRoot", "fallback", "rhs", "remaps",
        ],
    )?;
    let mut axes: [Vec<f64>; 2] = std::array::from_fn(|_| Vec::with_capacity(spec.steps + 1));
    let mut fields: [Vec<f64>; 7] = std::array::from_fn(|_| Vec::with_capacity(spec.steps + 1));
    let mut source = Vec::with_capacity(if spec.ax12.is_some() {
        spec.steps + 1
    } else {
        0
    });
    let mut ledger = [0_f64; 3];
    let mut root = 0_f64;
    let mut fallback = 0_f64;
    let mut rhs = 0.;
    let mut remaps = 0.;
    let mut tmin = f64::INFINITY;
    let mut tmax = 0_f64;
    let mut row = StringRecord::new();
    let mut numbers = vec![0.; csv.headers()?.len()];
    while csv.read_record(&mut row)? {
        for (v, s) in numbers.iter_mut().zip(row.iter()) {
            *v = s.parse::<f64>()?;
            if !v.is_finite() {
                return Err("nonfinite native history".into());
            }
        }
        let [a, t, h, y, z, xe, temp, sn, su, nr, ur, pr, r, fb, nrhs, nremap] =
            cols.map(|k| numbers[k]);
        if !(0.0..=1.0).contains(&h) || y < 0. || z < 0. || y + z > 1. + 1e-13 || temp <= 0. {
            return Err("invalid gas state".into());
        }
        axes[0].push(a);
        axes[1].push(t);
        for (v, x) in fields
            .iter_mut()
            .zip([h, 1. - h, 1. - y - z, y, z, xe, temp])
        {
            v.push(x);
        }
        for (q, x) in ledger.iter_mut().zip([
            nr.abs() / sn.max(1.),
            ur.abs() / su.max(1.),
            pr.abs() / su.max(1.),
        ]) {
            *q = q.max(x);
        }
        if spec.ax12.is_some() {
            source.push(sn);
        }
        root = root.max(r);
        fallback = fallback.max(fb);
        rhs = nrhs;
        remaps = nremap;
        tmin = tmin.min(temp);
        tmax = tmax.max(temp);
    }
    if axes[0].len() != spec.steps + 1
        || axes[0].first() != Some(&(1. / 21.))
        || axes[0].last() != Some(&0.2)
        || ledger.iter().any(|&x| x >= 1e-8)
        || (!spec.permit_point_carriers && (root > 1e-13 || fallback != 0.))
    {
        return Err("native row count, interval, ledger, root or carrier invariant".into());
    }
    if let Some(s) = &spec.ax12 {
        if (fields[6][0] - s.initial_temperature).abs() >= 1e-8 || tmin < 1. || tmax > 1e6 {
            return Err("AX12 initial or admissible gas temperature".into());
        }
    }
    let mut samples = [vec![], vec![]];
    for c in 0..2 {
        let idx = pchip::cells(&axes[c], &query[c])?;
        samples[c].reserve(7 * idx.len());
        for field in &fields {
            samples[c].extend(pchip::sample(&axes[c], field, &query[c], &idx)?);
        }
    }
    Ok(History {
        samples,
        source,
        check: json!({"ledgers":{"Nres":ledger[0],"Ures":ledger[1],"photUres":ledger[2]},
        "root_linf":root,"fallback":fallback as u64,"newton_rhs":rhs as u64,"remaps":remaps as u64,"steps":spec.steps,"T_range_K":[tmin,tmax]}),
    })
}
// One state, one directed difference, or a difference of signed responses.
// The parenthesization of the four-history interaction is significant.
fn signal(ids: &[String], all: &BTreeMap<&str, History>, clock: usize) -> Result<Vec<f64>> {
    let read = |id: &str| -> Result<&[f64]> {
        Ok(&all
            .get(id)
            .ok_or_else(|| format!("unknown history {id}"))?
            .samples[clock])
    };
    let signal: Vec<f64> = match ids {
        [a] => read(a)?.to_vec(),
        [a, b] => read(a)?.iter().zip(read(b)?).map(|(x, y)| x - y).collect(),
        [a, b, c, d] => read(a)?
            .iter()
            .zip(read(b)?)
            .zip(read(c)?.iter().zip(read(d)?))
            .map(|((x, y), (z, w))| (x - y) - (z - w))
            .collect(),
        _ => return Err("a signal requires one, two, or four histories".into()),
    };
    if signal.iter().any(|v| !v.is_finite()) {
        return Err("nonfinite signed native response".into());
    }
    Ok(signal)
}
fn score(job: &Job, threads: usize, lanes: bool) -> Result<Value> {
    if threads == 0 || threads > 32 {
        return Err("threads range 1..32".into());
    }
    let query = queries(&job.queries)?;
    let floor = floors(&job.floor_source)?;
    let pool = rayon::ThreadPoolBuilder::new()
        .num_threads(threads)
        .build()?;
    let work: Vec<_> = job.histories.iter().collect();
    let loaded: Vec<Result<(&str, History)>> = pool.install(|| {
        work.par_iter()
            .map(|(id, s)| {
                Ok((
                    id.as_str(),
                    history(s, &query).map_err(|e| format!("{id}: {e}"))?,
                ))
            })
            .collect()
    });
    let all = loaded.into_iter().collect::<Result<BTreeMap<_, _>>>()?;
    let mut checks = BTreeMap::new();
    for (id, s) in &job.histories {
        let current = &all[id.as_str()];
        let mut check = current.check.clone();
        if let Some(v) = &s.ax12 {
            let base = &all
                .get(v.source_baseline.as_str())
                .ok_or("missing AX12 baseline history")?
                .source;
            if base.len() != current.source.len() {
                return Err("source length mismatch".into());
            }
            let mut max = 0_f64;
            for (b, n) in base.iter().zip(&current.source).skip(1) {
                let ratio = n / (v.source_factor * b);
                if !ratio.is_finite() {
                    return Err("invalid source ratio".into());
                }
                max = max.max((ratio - 1.).abs());
            }
            if max >= 2e-13 {
                return Err("AX12 source history mismatch".into());
            }
            check["max_source_ratio_error"] = json!(max);
        }
        checks.insert(id, check);
    }
    let pairs: Vec<_> = job.comparisons.iter().collect();
    let results: Vec<Result<(&str, Value)>> = pool.install(|| {
        pairs
            .par_iter()
            .map(|(id, p)| {
                let mut out = serde_json::Map::new();
                for c in 0..2 {
                    let lo = signal(&p.low, &all, c)?;
                    let hi = signal(&p.high, &all, c)?;
                    out.insert(
                        CLOCKS[c].to_string(),
                        metric::agreement(&lo, &hi, &floor[c], lanes)?,
                    );
                }
                Ok((id.as_str(), Value::Object(out)))
            })
            .collect()
    });
    let mut output = json!({"fields":FIELDS,"floors":{"fixed_a":floor[0],"fixed_t":floor[1]},"checks":checks,
        "comparisons":results.into_iter().collect::<Result<BTreeMap<_,_>>>()?});
    if !job.exports.is_empty() {
        output["coordinates"] = json!({"fixed_a":query[0],"fixed_t":query[1]});
        for (label, ids) in &job.exports {
            for c in 0..2 {
                output["samples"][label][CLOCKS[c]] = json!(signal(ids, &all, c)?);
            }
        }
    }
    Ok(output)
}
fn main() -> Result<()> {
    let a: Vec<_> = env::args().collect();
    if a.len() != 5 {
        return Err("usage: rei_history_score JOB.json OUTPUT.json THREADS scalar|auto".into());
    }
    let lanes = match a[4].as_str() {
        "scalar" => false,
        "auto" => true,
        _ => return Err("invalid lanes".into()),
    };
    let job: Job = serde_json::from_reader(File::open(&a[1])?)?;
    let n = a[3].parse()?;
    let begin = std::time::Instant::now();
    let out = score(&job, n, lanes)?;
    std::fs::write(&a[2], serde_json::to_vec(&out)?)?;
    eprintln!(
        "threads={n} avx={} histories={} comparisons={} elapsed_s={:.6}",
        lanes && metric::avx_available(),
        job.histories.len(),
        job.comparisons.len(),
        begin.elapsed().as_secs_f64()
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn finite_histories_with_overflowing_signed_response_fail() {
        let h = |x| History {
            samples: [vec![x], vec![x]],
            source: vec![],
            check: Value::Null,
        };
        let all = BTreeMap::from([
            ("a", h(1e308)),
            ("b", h(-1e308)),
            ("c", h(-1e308)),
            ("d", h(0.)),
        ]);
        assert!(signal(&["a".into(), "b".into()], &all, 0).is_err());
        assert!(signal(&["a".into(), "d".into(), "c".into(), "d".into()], &all, 0).is_err());
    }
}
