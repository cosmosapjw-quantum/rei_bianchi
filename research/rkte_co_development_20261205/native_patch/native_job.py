"""Prepare native-scorer inputs and invoke Rust. This module handles files and process I/O."""
import argparse
import json
import os
from pathlib import Path
import subprocess

PIN = "50fa4aeeb506692ce072573abf54fd3b28141fc1"
THREE_LEVEL = "research/rei_rust_integrated_20261202/reference/THREE_LEVEL.json"
QUERY = "research/rei_receiver_cells_20261202/queries.csv"
SCENARIOS = ("BASE", "FESC_025", "TGAS20K")


class Job:
    def __init__(self, repo, directory):
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        inputs = {}
        for key, name in (("floor_source", THREE_LEVEL), ("queries", QUERY)):
            path = self.directory / Path(name).name
            data = subprocess.check_output(["git", "-C", str(repo), "show", f"{PIN}:{name}"])
            if path.exists() and path.read_bytes() != data:
                raise ValueError(f"Conflicting source file {path}")
            path.write_bytes(data)
            inputs[key] = str(path)
        self.data = {**inputs, "histories": {}, "comparisons": {}}

    def history(self, name, path, steps, *, carriers=False, variant=None):
        path = Path(path).resolve()
        if not path.is_file() and path.with_suffix(".csv.gz").is_file():
            path = path.with_suffix(".csv.gz")
        if not path.is_file():
            raise FileNotFoundError(path)
        row = dict(path=str(path), steps=steps, permit_point_carriers=carriers)
        if variant is not None:
            row["ax12"] = variant
        self.data["histories"][name] = row
        return name

    def pair(self, name, paths, steps, *, carriers=False):
        # Directed PLUS minus ZERO. Source paths are keyed by geometry explicitly.
        return [self.history(f"{name}/{case}", paths[case], steps, carriers=carriers)
                for case in ("PLUS", "ZERO")]

    def compare(self, key, low, high):
        self.data["comparisons"][key] = {"low": low, "high": high}

    def write(self, filename="job.json"):
        path = self.directory / filename
        path.write_text(json.dumps(self.data, indent=2) + "\n")
        return path


def fresh(job, method, raw, levels, reference=None):
    def paths(folder, n):
        return {c: Path(folder) / f"{c}_{n}.csv" for c in ("ZERO", "PLUS")}
    states = {n: job.pair(f"{method}/{n}", paths(raw, n), 16*n) for n in levels}
    for lo, hi in zip(levels, levels[1:]):
        job.compare(f"{method}/refinement_{lo}_{hi}", states[lo], states[hi])
    if reference:
        for n in levels:
            fixed = job.pair(f"fixed/{n}", paths(reference, n), 16*n)
            job.compare(f"{method}/fixed_vs_guarded_{n}", states[n], fixed)


def archive(job, source, replay=False, export_samples=False):
    source = Path(source)
    vig = source if replay else source / "vigilode_imex_stratified"
    edge = source / ("threshold" if replay else "threshold_upgrade")
    original = source/"baseline" if replay else edge/"baseline"
    def value(folder, name, n, nt, carriers=False):
        return job.pair(name, {c: folder/f"{c}_{n}.csv" for c in ("ZERO","PLUS")},
                        nt, carriers=carriers)
    states = {}
    for method, folder in (("baseline", original),("threshold", edge),("imex", vig/"campaign")):
        grids = (512,1024,2048) if method=="imex" else (512,1024,2048,4096)
        for n in grids:
            states[method,n,16384] = value(folder,f"{method}/{n}/16384",n,16384,method=="baseline")
        if export_samples and method != "imex":
            for n in grids:
                job.data.setdefault("exports",{})[f"{method}/{n}"] = states[method,n,16384]
        for lo,hi in zip(grids,grids[1:]):
            key = f"ax11/spectral_{lo}_{hi}" if method=="imex" else f"{method}/{lo}_{hi}"
            job.compare(key, states[method,lo,16384], states[method,hi,16384])
    for n in (512,1024,2048):
        job.compare(f"ax11/cross_method_{n}", states["threshold",n,16384],states["imex",n,16384])
    for nt in (8192,32768):
        states["imex",512,nt] = value(vig/f"time{nt}",f"imex/512/{nt}",512,nt)
    for lo,hi in ((8192,16384),(16384,32768)):
        job.compare(f"ax11/temporal_{lo}_{hi}",states["imex",512,lo],states["imex",512,hi])
    variants = {}
    for n in (256,512,1024):
        for s in SCENARIOS:
            pair=[]
            for case in ("PLUS","ZERO"):
                stem = f"{s}_{case}_{n}_{16*n}"
                variant = dict(initial_temperature=20.0 if s=="TGAS20K" else 8.098143045,
                               source_factor=1.25 if s=="FESC_025" else 1.0,
                               source_baseline=f"ax12/BASE_{case}_{n}_{16*n}")
                pair.append(job.history("ax12/"+stem,vig/"ax12"/(stem+".csv"),16*n,variant=variant))
            signals = {"shear":pair}
            if s != "BASE":
                baseline = variants[n,"BASE"]["shear"]
                signals.update(source_or_IC_ZERO=[pair[1],baseline[1]],
                               source_or_IC_PLUS=[pair[0],baseline[0]],interaction=pair+baseline)
            variants[n,s] = signals
    for lo,hi in ((256,512),(512,1024)):
        for s in SCENARIOS:
            for label,sig in variants[hi,s].items():
                job.compare(f"ax12/{lo}_{hi}/{s}/{label}",variants[lo,s][label],sig)


def executable(repo, explicit=None):
    if explicit:
        return Path(explicit).resolve()
    override = os.environ.get("REI_HISTORY_SCORE")
    if override:
        return Path(override).resolve()
    m = Path(repo).resolve()/"rust/rei_history_score/Cargo.toml"
    subprocess.run(["cargo","build","--release","--locked","--offline","--manifest-path",m],check=True)
    info=json.loads(subprocess.check_output(["cargo","metadata","--offline","--no-deps","--format-version","1","--manifest-path",m]))
    return Path(info["target_directory"])/"release/rei_history_score"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("repo","out"): p.add_argument(key,type=Path)
    p.add_argument("--fresh",type=Path,help="Directory containing fixed and guarded case subdirectories")
    p.add_argument("--archive",type=Path,help="Published bianchi_IGM_20261202 run directory")
    p.add_argument("--native",type=Path)
    p.add_argument("--threads",type=int,default=4)
    p.add_argument("--lanes",choices=["scalar","auto"],default="auto")
    args=p.parse_args()
    if not (args.archive or args.fresh):p.error("Provide --archive and/or --fresh")
    j = Job(args.repo,args.out)
    if args.fresh:
        fresh(j,"fixed",args.fresh/"fixed",(256,512))
        fresh(j,"guarded",args.fresh/"guarded",(256,512),args.fresh/"fixed")
    if args.archive: archive(j,args.archive)
    subprocess.run([executable(args.repo,args.native),j.write(),args.out/"native_results.json",
                    str(args.threads),args.lanes],check=True)
if __name__=="__main__": main()
