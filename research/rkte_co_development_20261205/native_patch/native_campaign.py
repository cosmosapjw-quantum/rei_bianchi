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
    from native_job import Job, fresh, executable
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
    report={"pin":"50fa4aeeb506692ce072573abf54fd3b28141fc1",
            "native_head":sp.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip(),
            "binary_sha256":hashlib.sha256(args.binary.read_bytes()).hexdigest(),"mode":args.mode,"runs":runs}
    if args.cases==["ZERO","PLUS"] and args.mode==8:
        job=Job(repo,root/"score")
        method="guarded" if args.reference else "fixed"
        fresh(job,method,root,args.levels,args.reference)
        scorer=executable(repo)
        output=root/"score/native_results.json"
        sp.run([scorer,job.write(),output,"4","auto"],check=True)
        results=json.loads(output.read_text())
        for key in ("fields","floors","checks"):
            report[key]=results[key]
        report["comparisons"]={k.split("/",1)[1]:v for k,v in results["comparisons"].items()}
        report["scorer_sha256"]=hashlib.sha256(scorer.read_bytes()).hexdigest()
    (root/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
if __name__=="__main__": main()
