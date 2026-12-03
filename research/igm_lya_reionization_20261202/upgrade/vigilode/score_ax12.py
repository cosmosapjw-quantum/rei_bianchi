"""Check direct parameter effects, signed shear and their interaction in the native AX12 convention."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.interpolate import PchipInterpolator
from compare_clocks import agreement, FIELDS, PIN

CASES = ("ZERO", "PLUS")
SCENARIOS = ("BASE", "FESC_025", "TGAS20K")
FLOOR = np.array([1e-7]*5 + [1.243904055128545e-7, .01])


def run(repo, data, cells, output):
    raw_q = subprocess.check_output(["git", "-C", repo, "show", PIN+":research/rei_receiver_cells_20261202/queries.csv"])
    query = np.genfromtxt(io.BytesIO(raw_q), delimiter=",", names=True)
    report = {"rei": PIN, "cells": cells, "steps_per_cell":16, "fields":FIELDS, "floors":FLOOR.tolist(),
              "query_sha256":hashlib.sha256(raw_q).hexdigest(), "checks":{}, "refinement":{}}
    states = {}
    for n in cells:
        for case in CASES:
            base_source = None
            for scenario in SCENARIOS:
                stem = f"{scenario}_{case}_{n}_{16*n}"
                raw = (data / (stem+".csv")).read_bytes()
                d = np.genfromtxt(io.BytesIO(raw), names=True, delimiter=",")
                x, y, z = [d[k] for k in ("xHII", "xHeII", "xHeIII")]
                assert len(d)==16*n+1 and d["a"][0]==1/21 and d["a"][-1]==.2
                assert np.isfinite(d.view("f8")).all() and d["T"].min() >= 1 and d["T"].max() <= 1e6
                assert np.all((x>=0)&(x<=1)&(y>=0)&(z>=0)&(y+z<=1+1e-13))
                assert abs(d["T"][0] - (20 if scenario=="TGAS20K" else 8.098143045)) < 1e-8
                if scenario=="BASE":
                    base_source=d["sourceN"].copy()
                factor=1.25 if scenario=="FESC_025" else 1.
                source_error=np.max(abs(d["sourceN"][1:]/(factor*base_source[1:])-1))
                assert source_error < 2e-13
                ledgers = {k:float(max(abs(d[k])/np.maximum(1.,d[norm]))) for k,norm in
                           (("Nres","sourceN"),("Ures","sourceU"),("photUres","sourceU"))}
                assert max(ledgers.values()) < 1e-8 and max(d["maxRoot"]) <= 1e-13 and d["fallback"][-1]==0
                report["checks"][stem] = {"sha256":hashlib.sha256(raw).hexdigest(), "ledgers":ledgers,
                                          "root_linf":float(max(d["maxRoot"])), "T_range_K":[float(d["T"].min()),float(d["T"].max())],
                                          "max_source_ratio_error":float(source_error)}
                fields = np.stack((x,1-x,1-y-z,y,z,d["xe"],d["T"]))
                for clock in query.dtype.names:
                    assert np.all(np.diff(d[clock])>0)
                    values = PchipInterpolator(d[clock],fields,axis=1,extrapolate=False)(query[clock])
                    assert values.shape==(7,611) and np.isfinite(values).all()
                    states[n,case,scenario,clock] = values
    def signals(n, scenario, clock):
        zero, plus = (states[n,k,scenario,clock] for k in CASES)
        shear = plus - zero
        if scenario=="BASE":
            return {"shear":shear}
        b0, bp = (states[n,k,"BASE",clock] for k in CASES)
        return {"shear":shear,"source_or_IC_ZERO":zero-b0,
                "source_or_IC_PLUS":plus-bp,"interaction":shear-(bp-b0)}
    for lo,hi in zip(cells,cells[1:]):
        table = report["refinement"][f"{lo}_{hi}"] = {}
        for clock in query.dtype.names:
            table[clock]={}
            for scenario in SCENARIOS:
                coarse=signals(lo,scenario,clock)
                fine=signals(hi,scenario,clock)
                table[clock][scenario]={}
                for label, value in fine.items():
                    metric=agreement(coarse[label],value,FLOOR)
                    active=abs(value)>=FLOOR[:,None]
                    metric["field_active"]=dict(zip(FIELDS,active.sum(1).tolist()))
                    err=abs(value-coarse[label])
                    metric["max_inactive_floor_units"]=float(np.max(np.where(~active,err/FLOOR[:,None],0)))
                    table[clock][scenario][label]=metric
    output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    for grids, clocks in report["refinement"].items():
        for clock, scenarios in clocks.items():
            for scenario, signals_ in scenarios.items():
                print(grids,clock,scenario," ".join(f"{k}={m['miss']}/{m['active']}({m['max_relative_active']:.3g})" for k,m in signals_.items()))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("cells", type=int, nargs="+")
    args=p.parse_args()
    run(args.repo,args.data,args.cells,args.output)
