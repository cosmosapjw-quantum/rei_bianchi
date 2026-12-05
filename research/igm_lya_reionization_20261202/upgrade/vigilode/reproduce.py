"""Run one byte-verifiable validation case or replay all refinement ladders."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from prepare_cases import prepare, HERE


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo", type=Path, help="REI Git checkout containing the pinned object")
    cli.add_argument("output", type=Path, help="New directory for the extracted producer and histories")
    cli.add_argument("--suite", choices=["smoke","all"], default="smoke")
    cli.add_argument("--workers", type=int, default=2)
    args = cli.parse_args()
    repo, root = args.repo.resolve(), args.output.resolve()
    root.mkdir(parents=True,exist_ok=False)
    crate = prepare(repo,root/"producer")
    for label,features in (("midpoint",[]),("imex",["--features","vig-imex"])):
        subprocess.run(["cargo","build","--offline","--locked","--release","--example","ax12",
                        "--target-dir",str(root/"target"),"--manifest-path",str(crate/"Cargo.toml"),*features],check=True)
        shutil.copy2(root/"target/release/examples/ax12",root/label)
    variants = ("BASE","FESC_025","TGAS20K")
    def simulate(item):
        method, n, nt, geom, mode, scenario, outfile = item
        outfile.parent.mkdir(parents=True,exist_ok=True)
        with outfile.open("wb") as stdout, outfile.with_suffix(".log").open("wb") as stderr:
            subprocess.run([root/method,geom,str(n),str(nt),"1","3","8",str(mode),scenario],
                           cwd=root/"producer",stdout=stdout,stderr=stderr,check=True)
    if args.suite=="smoke":
        path = root/"ax12"/"FESC_025_ZERO_256_4096.csv"
        simulate(("imex",256,4096,"ZERO",8,"FESC_025",path))
        receipt=json.loads((HERE/"ax12_full.json").read_text())
        actual=hashlib.sha256(path.read_bytes()).hexdigest()
        expected=next(row["sha256"] for name,row in receipt["checks"].items()
                      if "FESC_025" in name and "ZERO" in name and "256" in name)
        print("Native SHA256",actual,"archived",expected,flush=True)
        if expected!=actual:
            raise SystemExit("Raw CSV differs. Compare floating-point values with the supplied per-clock scorer.")
        return
    jobs = []
    for geom in ("ZERO","PLUS"):
        for n in (512,1024,2048,4096):
            for folder,mode in (("baseline",1),("threshold",8)):
                jobs.append(("midpoint",n,16384,geom,mode,"BASE",root/folder/f"{geom}_{n}.csv"))
            if n<=2048:
                jobs.append(("imex",n,16384,geom,8,"BASE",root/"campaign"/f"{geom}_{n}.csv"))
        for nt in (8192,32768):
            jobs.append(("imex",512,nt,geom,8,"BASE",root/f"time{nt}"/f"{geom}_512.csv"))
        for n in (256,512,1024):
            for scenario in variants:
                jobs.append(("imex",n,16*n,geom,8,scenario,root/"ax12"/f"{scenario}_{geom}_{n}_{16*n}.csv"))
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(simulate,jobs))
    # History production remains native. Rust fits and evaluates both clocks,
    # scores signed coordinates, and calculates all exported response arrays.
    interface = repo / "research/rkte_co_development_20261205/native_patch"
    sys.path.insert(0,str(interface))
    from native_job import Job, archive, executable
    from replay_exports import legacy_outputs
    job=Job(repo,root/"score")
    archive(job,root,replay=True,export_samples=True)
    native=root/"score/native_results.json"
    subprocess.run([executable(repo),job.write(),native,str(args.workers),"auto"],check=True)
    legacy_outputs(job.data,json.loads(native.read_text()),root)


if __name__=="__main__":
    main()
