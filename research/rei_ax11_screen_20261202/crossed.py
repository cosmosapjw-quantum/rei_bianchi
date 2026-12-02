"""Audit all original signed receiver queries on the crossed 512/1024 by 8192/16384 rectangle."""
import csv
import gzip
import io
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

D = Path(__file__).resolve().parent
BASE = D.parent / "rei_receiver_cells_20261202"
REFERENCE = D.parent / "rei_rust_integrated_20261202" / "reference"
FLOORS = json.loads((REFERENCE / "THREE_LEVEL.json").read_text())["rows"]
TARGETS = np.load(REFERENCE / "THREE_LEVEL.npz")
NAMES = ("x_HII","x_HI","x_HeI","x_HeII","x_HeIII","xe_per_H","temperature_K")

def read(case, key):
    old = {"ll":(512,8192),"hl":(1024,8192),"lh":(512,16384)}
    if key in old:
        c,t = old[key]
        path = BASE / f"{case}_C{c}_T{t}_A1_G3_P1.csv"
        expected = t
    else:
        path = D / "histories" / f"{key}_{case}.csv.gz"
        expected = 16384 if key=="hh" else 12288
    h = np.genfromtxt(path,delimiter=",",names=True)
    assert len(h)==expected+1 and h["a"][0]==1/21 and h["a"][-1]==.2
    assert all(np.isfinite(h[k]).all() for k in h.dtype.names)
    assert all((np.diff(h[k])>0).all() for k in ("a","time_s"))
    assert (h["T"]>0).all() and (h["xHII"]>=0).all() and (h["xHII"]<=1).all()
    assert (h["xHeII"]>=0).all() and (h["xHeIII"]>=0).all() and (h["xHeII"]+h["xHeIII"]<=1+1e-13).all()
    for k,src in (("Nres","sourceN"),("Ures","sourceU"),("photUres","sourceU")):
        assert (abs(h[k])<1e-8*np.maximum(1.,h[src])).all()
    assert max(h["maxRoot"])<=1e-13
    return h

def sample(h, coord, q):
    x,y,z = h["xHII"],h["xHeII"],h["xHeIII"]
    v=np.array((x,1-x,1-y-z,y,z,h["xe"],h["T"]))
    assert min(q)>=h[coord][0] and max(q)<=h[coord][-1]
    return PchipInterpolator(h[coord],v,axis=1,extrapolate=False)(q)

def main():
    hist={(case,key):read(case,key) for case in ("PLUS","ZERO")
          for key in ("ll","hl","lh","hh","pilot","uniform")}
    results={}
    ledgers={}
    milestones={}
    for key,h in hist.items():
        label = "_".join(key)
        ledgers[label] = {k: float(np.max(np.abs(h[k]))) for k in ("Nres","Ures","photUres","maxRoot")}
        ledgers[label]["rhs"] = int(h["rhs"][-1])
        milestones[label]={}
        for x in (.1,.5,.9):
            hit=np.flatnonzero(h["xHII"]>=x)
            if len(hit)==0:
                milestones[label][str(x)]=None
                continue
            j=hit[0]
            assert j>0
            u=(x-h["xHII"][j-1])/(h["xHII"][j]-h["xHII"][j-1])
            a,t=(h[n][j-1]+u*(h[n][j]-h[n][j-1]) for n in ("a","time_s"))
            milestones[label][str(x)]={"a":float(a),"zbar":float(1/a-1),"proper_s":float(t)}
    with gzip.GzipFile(D/"signed_fields.csv.gz","wb",mtime=0) as gz, io.TextIOWrapper(gz,newline="") as f:
        out=csv.writer(f)
        out.writerow(["clock","coordinate","field","active","Dfine","time","cells","diagonal","mixed","pilot","uniform"])
        for name,dim in (("fixed_a","a"),("fixed_t","time_s")):
            q=TARGETS[name+"_coordinate"]
            assert len(q)==611
            delta={key:sample(hist["PLUS",key],dim,q)-sample(hist["ZERO",key],dim,q)
                   for key in ("ll","hl","lh","hh","pilot","uniform")}
            fine=delta["hh"]
            err={"time":fine-delta["hl"],"cells":fine-delta["lh"],"diagonal":fine-delta["ll"],
                 "mixed":fine-delta["hl"]-delta["lh"]+delta["ll"],
                 "pilot":fine-delta["pilot"],"uniform":fine-delta["uniform"]}
            results[name]={}
            for j,field in enumerate(NAMES):
                floor=FLOORS[name]["observables"][field]["floor"]
                active=np.abs(fine[j])>=floor
                row={"active":int(active.sum()),"floor":floor}
                for k,e in err.items():
                    ratio=abs(e[j,active])/abs(fine[j,active])
                    row[k]={"miss":int((ratio>=.1).sum()),"max_ratio":float(ratio.max()) if ratio.size else None,
                            "max_abs":float(abs(e[j]).max()),"inactive_max_abs":float(abs(e[j,~active]).max()) if (~active).any() else None}
                results[name][field]=row
                for i,qi in enumerate(q):
                    out.writerow([name,qi,field,int(active[i]),fine[j,i],*(e[j,i] for e in err.values())])
    totals={n:{"active":sum(r["active"] for r in v.values()),
               **{k:sum(r[k]["miss"] for r in v.values()) for k in ("time","cells","diagonal","mixed","pilot","uniform")}}
            for n,v in results.items()}
    full={"totals":totals,"fields":results,"ledgers":ledgers,"milestones":milestones,
          "mixed_note":"10% here classifies a numerical interaction, not a native AX11 acceptance test."}
    (D/"AX11.json").write_text(json.dumps(full,indent=2)+"\n")
    print(json.dumps(totals,indent=2))

if __name__=="__main__":
    main()
