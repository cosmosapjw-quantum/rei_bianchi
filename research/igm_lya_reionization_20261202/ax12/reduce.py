"""Summarize paired native AX12 runs. Execute from the run directory."""
from pathlib import Path
import hashlib
import json
import csv
import sys
import numpy as np
from scipy.interpolate import PchipInterpolator

grids = [int(n) for n in sys.argv[1:]] or [128, 256, 512]
scenarios = ("BASE", "FESC_025", "TGAS20K")
cases = ("ZERO", "PLUS")
slices = np.genfromtxt("research/rei_receiver_cells_20261202/queries.csv", delimiter=",", names=True)
fields = ["xHII", "xHeII", "xHeIII", "xe", "T"]
def vals(data, clock, at, field):
    return PchipInterpolator(data[clock], data[field], extrapolate=False)(at)
def median_z(d):
    i = np.flatnonzero(d["xHII"]>=0.5)[0]
    a = np.interp(0.5, d["xHII"][i-1:i+1], d["a"][i-1:i+1])
    return 1/a-1
hist = {}
runs = {}
for n in grids:
    for v in scenarios:
        for q in cases:
            stem = f"{v}_{q}_{n}_{16*n}"
            p = Path(stem+".csv")
            assert Path(stem+".exit").read_text()=="0"
            d = np.genfromtxt(p, delimiter=",", names=True)
            assert len(d)==16*n+1 and np.isfinite(d.view("f8")).all()
            assert np.all(np.diff(d["a"])>0) and abs(d["a"][-1]-0.2)<1.e-15
            assert np.all((d["xHII"]>=0)&(d["xHII"]<=1)) and np.all(d["T"]>0)
            assert np.all(d["xHeII"]+d["xHeIII"]<=1.0000000001)
            assert abs(d["T"][0]-(20 if v=="TGAS20K" else 8.098143045064857))<1.e-10
            hist[n,v,q]=d
            runs[stem]=dict(csv_hash=hashlib.sha256(p.read_bytes()).hexdigest(), count=len(d), T0=d["T"][0],
                z_half_HII=median_z(d), endpoint={f:d[f][-1] for f in fields},
                max_rel_N=np.max(abs(d["Nres"])/np.maximum(d["sourceN"],1)),
                max_rel_U=np.max(abs(d["Ures"])/np.maximum(d["sourceU"],1)))
            if v!="BASE":
                base=hist[n,"BASE",q]
                np.testing.assert_allclose(d["sourceN"],(1.25 if v=="FESC_025" else 1)*base["sourceN"],rtol=2e-13)
summary=dict(original_node="AX12", ref="50fa4aeeb506692ce072573abf54fd3b28141fc1", status="conditional finite-grid sensitivity; full AX11/AX12 not admitted",
          grids=grids, runs=runs, clock_summary={}, convergence={})
for clock in ("a","time_s"):
    at=slices[clock]
    assert len(at)==611
    y = {(n,v,q,f):vals(d,clock,at,f) for (n,v,q),d in hist.items() for f in fields}
    assert all(np.isfinite(w).all() for w in y.values())
    rr={}
    for v in scenarios[1:]:
        rr[v]={}
        for f in fields:
            fine=grids[-1];coarse=grids[-2]
            diffs = {n:{q:y[n,v,q,f]-y[n,"BASE",q,f] for q in cases} for n in grids}
            dx=diffs[fine]["ZERO"]; plus=diffs[fine]["PLUS"]
            rr[v][f]=dict(max_abs_variant_ZERO=np.max(np.abs(dx)), max_abs_variant_PLUS=np.max(np.abs(plus)),
                max_abs_grid_discrepancy_in_variant_ZERO=np.max(np.abs(dx-diffs[coarse]["ZERO"])),
                max_abs_variant_shear_interaction=np.max(np.abs(plus-dx)),
                max_abs_grid_discrepancy_in_interaction=np.max(np.abs(plus-dx-(diffs[coarse]["PLUS"]-diffs[coarse]["ZERO"]))))
    summary["clock_summary"][clock]=rr
for v in scenarios:
    summary["convergence"][v]={q:[median_z(hist[n,v,q]) for n in grids] for q in cases}
with open("summary.json","w") as fp: json.dump(summary,fp,indent=2,allow_nan=False)
with open("history_sample.csv","w") as fp:
    w=csv.writer(fp)
    w.writerow(["scenario","case","ncell","time_steps","native_index","a","time_s",*fields])
    for v in scenarios:
        for q in cases:
            n=grids[-1]
            for i,r in enumerate(hist[n,v,q][::16*n//96]):
                w.writerow([v,q,n,16*n,i*(16*n//96),r["a"],r["time_s"],*[r[f] for f in fields]])
            r=hist[n,v,q][-1]
            if (16*n)%(16*n//96): w.writerow([v,q,n,16*n,16*n,r["a"],r["time_s"],*[r[f] for f in fields]])
