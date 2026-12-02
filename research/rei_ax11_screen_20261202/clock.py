"""Construct a fixed-work nested clock from signed 512-cell pilot histories."""
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator as P

D = Path(__file__).resolve().parent
base = D.parent / "rei_receiver_cells_20261202"
def load(case, steps):
    return np.genfromtxt(base / f"{case}_C512_T{steps}_A1_G3_P1.csv", delimiter=",", names=True)
pilot = {(c,n):load(c,n) for c in ("PLUS","ZERO") for n in (8192,16384)}
a = pilot["ZERO",8192]["a"]
mid = np.sqrt(a[:-1]*a[1:])
def fields(h):
    x,y,z=h["xHII"],h["xHeII"],h["xHeIII"]
    return (x,1-x,1-y-z,y,z,h["xe"],h["T"])
def delta(n):
    ph,zh=pilot["PLUS",n],pilot["ZERO",n]
    return np.array([P(ph["a"],pv)(mid)-P(zh["a"],zv)(mid)
                     for pv,zv in zip(fields(ph),fields(zh))])
import json
ref = json.loads((D.parent/"rei_rust_integrated_20261202/reference/THREE_LEVEL.json").read_text())
names=("x_HII","x_HI","x_HeI","x_HeII","x_HeIII","xe_per_H","temperature_K")
floor=np.array([ref["rows"]["fixed_a"]["observables"][name]["floor"] for name in names])[:,None]
lo, hi = delta(8192), delta(16384)
score = np.max(np.abs(hi-lo)/np.maximum(floor,np.abs(hi)),axis=0)
keep = np.argsort(-score,kind="stable")[:len(mid)//2]
clock = np.sort(np.r_[a,mid[keep]])
assert len(clock)==12289 and np.isfinite(score).all() and (np.diff(clock)>0).all()
np.savetxt(D/"pilot_clock.txt",clock,fmt="%.17e")
print("intervals",len(clock)-1,"refined",len(keep),"score_min",score[keep].min(),"score_max",score.max())
