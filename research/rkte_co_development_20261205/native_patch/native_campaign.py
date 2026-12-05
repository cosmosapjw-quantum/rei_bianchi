"""Run one REI native receiver grid and score signed refinement on the pinned clocks."""
import argparse, hashlib, io, json, re, subprocess as sp, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for s in ("repo","binary","output"): p.add_argument(s,type=Path)
    p.add_argument("--mode",type=int,default=8);p.add_argument("--levels",type=int,nargs="+",default=[256,512])
    p.add_argument("--cases",nargs="+",default=["ZERO","PLUS"])
    p.add_argument("--reference",type=Path)
    args=p.parse_args(); repo=args.repo.resolve(); root=args.output.resolve()
    root.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(repo/"research/igm_lya_reionization_20261202/upgrade/vigilode"))
    import numpy as np
    from compare_clocks import CLOCKS,FIELDS,PIN,REF,agreement,load_pair
    def pinned(suffix):
        return sp.check_output(["git","-C",str(repo),"show",PIN+":"+REF+suffix])
    q=np.load(io.BytesIO(pinned(".npz"))); query={k:q[k+"_coordinate"] for k in CLOCKS}
    r=json.loads(pinned(".json"))["rows"]
    floors={k:np.array([r[k]["observables"][f]["floor"] for f in FIELDS]) for k in CLOCKS}
    def simulate(item):
        n,case=item; argv=[str(args.binary.resolve()),case,str(n),str(16*n),"1","3","8",str(args.mode)]
        path=root/f"{case}_{n}.csv"; begin=time.monotonic()
        with path.open("wb") as f, path.with_suffix(".log").open("wb") as log:
            sp.run(argv,cwd=repo,stdout=f,stderr=log,check=True)
        dt=time.monotonic()-begin
        receipt=dict(argv=argv,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),exit=0,wall_s=dt)
        m=re.search(r"vig-auto intervals=(\d+) explicit=(\d+) implicit_retry=(\d+) residual_calls=(\d+)",path.with_suffix(".log").read_text())
        if m:
            receipt["routing"]=dict(zip(("intervals","explicit","implicit_retry","residual_calls"),map(int,m.groups())))
        return f"{case}_{n}",receipt
    with ThreadPoolExecutor(max_workers=2) as pool:
        runs=dict(pool.map(simulate,[(n,case) for n in args.levels for case in args.cases]))
    report={"pin":PIN,"native_head":sp.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip(),
            "binary_sha256":hashlib.sha256(args.binary.read_bytes()).hexdigest(),"mode":args.mode,
            "runs":runs,"floors":{k:v.tolist() for k,v in floors.items()},"fields":list(FIELDS)}
    if args.cases==["ZERO","PLUS"] and args.mode==8:
        checks={}; states={}
        refstates={}
        for n in args.levels:
            states[n]=load_pair(root,n,16*n,query,checks,f"fresh_{n}")
            if args.reference:refstates[n]=load_pair(args.reference.resolve(),n,16*n,query,checks,f"matched_{n}")
        rep={f"refinement_{l}_{h}":{k:agreement(states[l][k],states[h][k],floors[k]) for k in CLOCKS} for l,h in zip(args.levels,args.levels[1:])}
        for n in refstates:
            rep[f"fixed_vs_guarded_{n}"]={k:agreement(states[n][k],refstates[n][k],floors[k]) for k in CLOCKS}
        report.update(checks=checks,comparisons=rep)
    (root/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
if __name__=="__main__": main()
