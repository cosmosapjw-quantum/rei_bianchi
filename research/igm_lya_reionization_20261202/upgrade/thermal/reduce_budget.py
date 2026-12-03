"""Reduce accepted-step logs. Outputs preserve signed integrated kelvins per bin."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

CASES = ("BASE", "FESC_025", "TGAS20K")
CHANNELS = ("particles", "expansion", "photo_HI", "photo_HeI", "photo_HeII",
            "CI_HI", "CI_HeI", "CI_HeII", "CE_HI", "CE_HeI", "CE_HeII",
            "RR_HII", "RR_HeII", "RR_HeIII", "DR_HeII", "freefree", "Compton")
GROUPS = {"particles": [0], "expansion": [1], "photo_HI": [2],
          "photo_He": [3, 4], "coll_ion": [5, 6, 7], "coll_exc": [8, 9, 10],
          "recomb": [11, 12, 13, 14], "freefree": [15], "Compton": [16]}
MYR_S = 365.25 * 86400 * 1e6

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read_run(run, case, cells, original):
    path = run / f"{case}-{cells}.csv"
    state = np.genfromtxt(path, names=True, delimiter=",")
    with path.with_suffix(".log").open() as f:
        rows = np.loadtxt((line[6:] for line in f if line.startswith("THERM,")), delimiter=",")
    assert rows.shape == (16*cells, 4+len(CHANNELS))
    assert np.allclose(rows[:, 0], state["a"][1:], atol=0, rtol=2e-15)
    assert np.allclose(rows[:, 3], state["T"][1:], atol=0, rtol=2e-15)
    terms = rows[:, 4:]
    t = state["T"]
    defect = t[1:] - t[:-1] - terms.sum(axis=1)
    prehash = original["runs"][f"{case}_ZERO_{cells}_{16*cells}"]["csv_hash"]
    assert digest(path) == prehash
    metrics = {"csv_sha256": prehash, "accepted_steps": len(rows),
               "max_abs_step_closure_K": float(max(abs(defect))),
               "signed_end_closure_K": float(defect.sum()),
               "max_abs_cumulative_closure_K": float(max(abs(np.cumsum(defect))))}
    # Native nonlinear midpoint tolerance appears here; never fold defect into a rate.
    return state, rows[:, 2], terms, metrics

def at_cross(s, s0, dt, terms, terms0):
    diff = s["T"]-s0["T"]
    ix = np.flatnonzero(diff[:-1]*diff[1:] < 0)
    cumul = np.vstack((np.zeros(len(CHANNELS)), np.cumsum(terms - terms0, axis=0)))
    z = 1/s["a"]-1
    cross = []
    for i in ix:
        f = diff[i]/(diff[i]-diff[i+1])
        dk = cumul[i] + f*(cumul[i+1]-cumul[i])
        rates = MYR_S*(terms[i]-terms0[i])/dt[i]
        cross.append({"z": float((1-f)*z[i] + f*z[i+1]), "xHII_base": float((1-f)*s0["xHII"][i]+f*s0["xHII"][i+1]), "xHII_case":float((1-f)*s["xHII"][i]+f*s["xHII"][i+1]), "interpolated_T_K": float((1-f)*s["T"][i]+f*s["T"][i+1]),
            "individual_cumulative_contrast_K": {c:float(v) for c,v in zip(CHANNELS, dk)},
            "group_cumulative_contrast_K": {g:float(dk[k].sum()) for g,k in GROUPS.items()},
            "group_local_contrast_K_Myr": {g:float(rates[k].sum()) for g,k in GROUPS.items()},
            "differential_closure_K": float(diff[0]+dk.sum())})
    i = int(np.argmax(diff))
    return {"initial_dT_K": float(diff[0]), "end_dT_K": float(diff[-1]),
            "peak_dT_K":float(diff[i]),"z_peak":float(z[i]),"crossings":cross}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("original_summary",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    original=json.loads(args.original_summary.read_text())
    out = {"state_source_commit": original["ref"], "history_recipe_commit":"d97dbbbe788f576b3cce7a66ff2638dad73523d6","terms_order":CHANNELS,"grids":{}}
    for n in (256,512):
        runs=[read_run(args.run, v, n, original) for v in CASES]
        grid={"cases":{v:row[3] for v,row in zip(CASES, runs)}}
        for v, (s,dt,k,_) in zip(CASES[1:],runs[1:]):
            grid[v]=at_cross(s,runs[0][0],dt,k,runs[0][2])
        out["grids"][str(n)]=grid
    s0 = runs[0][0]
    nbins=256
    k_bin = np.stack([r[2].reshape(nbins,-1,len(CHANNELS)).sum(axis=1) for r in runs])
    dt_myr=runs[0][1].reshape(nbins,-1).sum(axis=1)/MYR_S
    stride=(len(s0)-1)//nbins
    np.savez_compressed(args.output/"thermal_budget.npz",z_edge=1/s0["a"][::stride]-1,
              cases=CASES, channel_names=CHANNELS,dt_Myr=dt_myr,dT_K=k_bin,
              T_edge_K=np.stack([r[0]["T"][::stride] for r in runs]),rate_K_Myr=k_bin/dt_myr[None,:,None])
    (args.output/"thermal_summary.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
