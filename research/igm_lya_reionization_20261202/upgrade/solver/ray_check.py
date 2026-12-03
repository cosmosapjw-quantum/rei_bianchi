"""Use the prescribed evolving-Voigt receiver on matched, improved gas histories."""
import argparse
from pathlib import Path
import hashlib
import json
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--data", type=Path, required=True,
                    help="Reionization release containing receiver.py and inputs/")
parser.add_argument("--output", type=Path, default=HERE)
args = parser.parse_args()
sys.path.insert(0, str(args.data.resolve()))
from receiver import ray, history

def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

a0, _, _, n0, _, _ = history(0)
nH_today = float(np.median(n0*a0**3))
u = np.arange(100., 1000.01, 10.)

def propagate(state):
    out = {}
    error = 0.
    for label, geom, mu, q in [("FLRW", "ZERO", 0., 0.), ("axial", "PLUS", 1., .01),
                              ("transverse", "PLUS", 0., .01)]:
        a, t, b, x, temp = state[geom]
        sts = (a, t, b, nH_today/a**3, x, temp)
        coarse, fine = (np.exp(-ray(q, mu, u, begin=1., end=10., order=order,
                                     ae=1/8, history_data=sts)) for order in (4, 8))
        error = max(error, float(np.max(np.abs(coarse-fine))))
        out[label] = fine
    out["direction_pp"] = 100*(out["axial"]-out["transverse"])
    return out, error

models = {}
with np.load(HERE/"ray_segments.npz", allow_pickle=False) as s:
    for tag in ("midpoint512", "midpoint1024", "midpoint2048", "midpoint4096","imex2048"):
        models[tag] = {g: (*s[g+"_atb"], *s[g+"_"+tag]) for g in ("ZERO", "PLUS")}
with np.load(HERE/"variant_segments.npz", allow_pickle=False) as s:
    for tag in ("BASE", "FESC_025"):
        models["imex1024_"+tag] = {g: s[tag+"_"+g] for g in ("ZERO", "PLUS")}
all_vals, errors = {}, {}
for key, states in models.items():
    all_vals[key], errors[key] = propagate(states)
assert max(errors.values()) < 5e-12
for key in all_vals:
    assert all(np.all((y>0)&(y<=1.)) for col,y in all_vals[key].items() if col!="direction_pp")
index = int(np.flatnonzero(u==200)[0])
values = {model: {col: float(y[index]) for col, y in row.items()} for model, row in all_vals.items()}
strong = values["imex1024_FESC_025"]["FLRW"]
weak = values["imex1024_BASE"]["FLRW"]
result = {"z_em":7, "screen_proper_Mpc":[1,10], "velocity_km_s":200, "quadrature_order":8,
          "nH_today_cm3":nH_today, "receiver_sha256":checksum(args.data/"receiver.py"),
          "input_sha256":{p:checksum(HERE/p) for p in ("ray_segments.npz","variant_segments.npz")},
          "max_quad4_to_quad8_all_velocities":max(errors.values()), "models":values,
          "matched_source_shift_pp_imex1024":100*(strong-weak),
          "matched_source_to_direction_ratio_imex1024":100*(strong-weak)/values["imex1024_BASE"]["direction_pp"]}
args.output.mkdir(parents=True, exist_ok=True)
(args.output/"ray_recheck.json").write_text(json.dumps(result,indent=2)+"\n")
np.savez_compressed(args.output/"ray_recheck_spectra.npz",u_kms=u,
                    **{model+"_"+col:y for model,row in all_vals.items() for col,y in row.items()})
print(json.dumps(result,indent=2))
